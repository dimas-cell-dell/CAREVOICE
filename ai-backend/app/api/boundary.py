from collections import deque
from hashlib import sha256
from hmac import compare_digest
from time import monotonic

from fastapi import HTTPException, WebSocket
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_AUDIO_BYTES = 200 << 20
MAX_MULTIPART_BYTES = MAX_AUDIO_BYTES + (64 << 10)
MAX_JSON_BYTES = 16 << 20


class AIBoundary:
    def __init__(self, app: ASGIApp, service_key: str, rate_per_minute: int) -> None:
        self.app = app
        self.key_digest = sha256(service_key.encode()).digest()
        self.rate_per_minute = rate_per_minute
        self.requests: deque[float] = deque()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope["type"]
        if scope_type not in {"http", "websocket"} or not scope["path"].startswith("/ai/v1/"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        supplied = sha256(headers.get("x-ai-service-key", "").encode()).digest()
        rejection: JSONResponse | None = None
        if not compare_digest(supplied, self.key_digest):
            rejection = JSONResponse({"detail": "unauthorized"}, status_code=401)
        else:
            now = monotonic()
            while self.requests and self.requests[0] <= now - 60:
                self.requests.popleft()
            if len(self.requests) >= self.rate_per_minute:
                rejection = JSONResponse({"detail": "rate_limited"}, status_code=429)
            else:
                self.requests.append(now)
        if rejection is not None:
            if scope_type == "websocket":
                await WebSocket(scope, receive, send).send_denial_response(rejection)
            else:
                await rejection(scope, receive, send)
            return
        if scope_type == "websocket":
            await self.app(scope, receive, send)
            return
        limit = MAX_MULTIPART_BYTES if scope["path"] == "/ai/v1/transcribe" else MAX_JSON_BYTES
        try:
            content_length = int(headers.get("content-length", "0"))
        except ValueError:
            await JSONResponse({"detail": "invalid_request"}, 400)(scope, receive, send)
            return
        if content_length > limit:
            await JSONResponse({"detail": "body_too_large"}, 413)(scope, receive, send)
            return
        received = 0

        async def bounded_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(413, "body_too_large")
            return message

        await self.app(scope, bounded_receive, send)
