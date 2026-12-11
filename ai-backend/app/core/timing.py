from threading import Thread
from typing import Any, Protocol


class Provider(Protocol):
    def identify(self) -> str: ...
    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str: ...
    def unload(self) -> None: ...


class AnalysisTimeout(Exception):
    pass


def generate_within(
    provider: Provider, prompt: str, data: str, schema: dict[str, Any], seconds: float
) -> str:
    # Ollama yang menahan respons tidak boleh menggantung permintaan; utas dibiarkan selesai
    # sendiri setelah batas waktu socket klien Ollama.
    outcome: list[str | BaseException] = []

    def run() -> None:
        try:
            outcome.append(provider.generate(prompt, data, schema))
        except BaseException as error:
            outcome.append(error)

    worker = Thread(target=run, daemon=True)
    worker.start()
    worker.join(max(0.0, seconds))
    if not outcome:
        raise AnalysisTimeout
    if isinstance(outcome[0], BaseException):
        raise outcome[0]
    return outcome[0]
