import http.client
import json
from collections.abc import Sequence
from math import isfinite
from typing import Any, cast
from urllib.parse import urlsplit

from app.api.schemas import ModelState

MAX_RESPONSE_BYTES = 1 << 20
MODEL_REQUEST_SECONDS = 240


class LLMError(Exception):
    pass


class OllamaClient:
    def __init__(self, origin: str, model: str) -> None:
        url = urlsplit(origin)
        self.host = url.hostname or "127.0.0.1"
        self.port = url.port or 80
        self.model = model
        self.digest = "unknown"
        self.state: ModelState = "unloaded"

    def request(self, path: str, payload: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            if payload is None:
                connection.request("GET", path)
            else:
                connection.request(
                    "POST",
                    path,
                    body=json.dumps(payload, ensure_ascii=False).encode(),
                    headers={"Content-Type": "application/json"},
                )
            response = connection.getresponse()
            if response.status != 200:
                raise LLMError("ollama_http_error")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise LLMError("ollama_response_too_large")
            parsed = json.loads(body)
            if not isinstance(parsed, dict):
                raise LLMError("ollama_invalid_response")
            return cast(dict[str, Any], parsed)
        except (OSError, http.client.HTTPException, ValueError):
            raise LLMError("ollama_unavailable") from None
        finally:
            connection.close()

    def identify(self) -> str:
        if self.digest == "unknown":
            models = self.request("/api/tags", None, 3).get("models", [])
            if not isinstance(models, list):
                raise LLMError("ollama_invalid_response")
            for entry in models:
                if (
                    isinstance(entry, dict)
                    and entry.get("name") == self.model
                    and isinstance(entry.get("digest"), str)
                ):
                    self.digest = entry["digest"]
                    break
            if self.digest == "unknown":
                raise LLMError("ollama_model_missing")
        return f"{self.model}@{self.digest[:12]}"

    def generate(
        self,
        prompt: str,
        data: str,
        schema: dict[str, Any],
        *,
        timeout: float = MODEL_REQUEST_SECONDS,
    ) -> str:
        self.state = "loading" if self.state != "loaded" else "loaded"
        try:
            result = self.request(
                "/api/chat",
                {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": data},
                    ],
                    "stream": False,
                    "format": schema,
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 2400},
                    "keep_alive": "2m",
                },
                timeout,
            )
        except LLMError:
            self.state = "error"
            raise
        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            self.state = "error"
            raise LLMError("ollama_invalid_response")
        self.state = "loaded"
        return cast(str, message["content"])

    def unload(self) -> None:
        self.request("/api/generate", {"model": self.model, "keep_alive": 0, "stream": False}, 10)
        self.state = "unloaded"

    def prime(self) -> None:
        # Muat lalu lepas model sekali agar bobot masuk cache berkas sistem operasi.
        # Analisis pertama setelah warmup tidak lagi membaca bobot dari disk dingin.
        self.request(
            "/api/generate",
            {"model": self.model, "prompt": "", "keep_alive": 0, "stream": False},
            MODEL_REQUEST_SECONDS,
        )
        self.state = "unloaded"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        response = self.request(
            "/api/embed", {"model": self.model, "input": list(texts), "keep_alive": 0}, 30
        )
        embeddings = response.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise LLMError("ollama_invalid_embeddings")
        vectors = []
        for values in embeddings:
            if (
                not isinstance(values, list)
                or not 1 <= len(values) <= 2048
                or not all(
                    isinstance(value, (float, int)) and isfinite(value) and abs(value) <= 1000
                    for value in values
                )
            ):
                raise LLMError("ollama_invalid_embeddings")
            vectors.append([float(value) for value in values])
        return vectors
