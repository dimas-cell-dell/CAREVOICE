import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from itertools import takewhile
from typing import Literal

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import Field, ValidationError

from app.api.schemas import Contract, Mode
from app.core.fake import LIVE_TEXT, FakeProvider
from app.core.stt import STTError

MAX_FRAME_BYTES = 64 * 1024
MAX_UTTERANCE_BYTES = 16_000 * 2 * 15
PARTIAL_BYTES = 16_000 * 2 // 4
LIVE_FIRST_BYTES = 16_000 * 2 * 6 // 10
LIVE_INTERVAL_BYTES = 16_000 * 2 * 8 // 10


class StreamCommand(Contract):
    t: Literal["start", "end", "bye"]
    ch: Literal[0, 1] | None = None
    id: int | None = Field(default=None, ge=0)


def same_word(pair: tuple[str, str]) -> bool:
    left, right = pair
    punctuation = ".,!?;:"
    return left.rstrip(punctuation).casefold() == right.rstrip(punctuation).casefold()


@dataclass
class Utterance:
    id: int
    pcm: bytearray = field(default_factory=bytearray)
    stable: list[str] = field(default_factory=list)
    previous: list[str] = field(default_factory=list)
    next_sample: int = LIVE_FIRST_BYTES

    def matches_stable(self, hypothesis: list[str]) -> bool:
        return len(hypothesis) >= len(self.stable) and all(
            map(same_word, zip(self.stable, hypothesis, strict=False))
        )

    def partial(self, hypothesis: str) -> tuple[str, str] | None:
        words = hypothesis.split()
        if not words or not self.matches_stable(words):
            return None
        agreed = sum(1 for _ in takewhile(same_word, zip(self.previous, words, strict=False)))
        self.stable.extend(words[len(self.stable) : agreed])
        self.previous = words
        return " ".join(self.stable), " ".join(words[len(self.stable) :])

    def final(self, hypothesis: str) -> str:
        words = hypothesis.split()
        if not self.matches_stable(words) or not words:
            words = self.previous
        return " ".join(self.stable + words[len(self.stable) :])


async def local_stream(
    socket: WebSocket, recognize: Callable[[bytes, Mode], Awaitable[str]]
) -> None:
    await socket.accept()
    await socket.send_json({"t": "ready"})
    await socket.send_json({"t": "status", "state": "loading"})
    active: dict[int, Utterance] = {}
    ready = False

    async def transcribe(utterance: Utterance, mode: Mode) -> str:
        nonlocal ready
        text = await recognize(bytes(utterance.pcm), mode)
        if not ready:
            await socket.send_json({"t": "status", "state": "ready"})
            ready = True
        return text

    async def finish(channel: int, utterance: Utterance) -> None:
        text = utterance.final(await transcribe(utterance, "1")) if utterance.pcm else ""
        event = {"ch": channel, "id": utterance.id}
        if text:
            await socket.send_json({"t": "final", "text": text, **event})
        else:
            await socket.send_json({"t": "drop", **event})

    try:
        while True:
            async with asyncio.timeout(90):
                event = await socket.receive()
            if event["type"] == "websocket.disconnect":
                return
            frame = event.get("bytes")
            if frame is not None:
                if len(frame) < 3 or len(frame) > MAX_FRAME_BYTES or len(frame) % 2 == 0:
                    await socket.send_json({"t": "error", "code": "invalid_frame"})
                    continue
                channel = frame[0]
                utterance = active.get(channel)
                if utterance is None:
                    continue
                remaining = MAX_UTTERANCE_BYTES - len(utterance.pcm)
                utterance.pcm.extend(frame[1 : 1 + remaining])
                size = len(utterance.pcm)
                if size == MAX_UTTERANCE_BYTES:
                    del active[channel]
                    await finish(channel, utterance)
                elif size >= utterance.next_sample:
                    utterance.next_sample = size + LIVE_INTERVAL_BYTES
                    pair = utterance.partial(await transcribe(utterance, "p"))
                    if pair is not None:
                        stable, tail = pair
                        await socket.send_json(
                            {
                                "t": "partial",
                                "ch": channel,
                                "id": utterance.id,
                                "stable": stable,
                                "tail": tail,
                            }
                        )
                continue
            try:
                command = StreamCommand.model_validate_json(event.get("text") or "")
            except ValidationError:
                await socket.send_json({"t": "error", "code": "invalid_command"})
                continue
            if command.t == "bye":
                await socket.close()
                return
            if command.ch is None or command.id is None:
                await socket.send_json({"t": "error", "code": "invalid_command"})
                continue
            if command.t == "start":
                active[command.ch] = Utterance(command.id)
            elif (utterance := active.get(command.ch)) and utterance.id == command.id:
                del active[command.ch]
                await finish(command.ch, utterance)
    except TimeoutError:
        await socket.close(code=1001)
    except STTError:
        await socket.send_json({"t": "error", "code": "stt_unavailable"})
        await socket.close(code=4503)
    except WebSocketDisconnect:
        return


async def fake_stream(socket: WebSocket, provider: FakeProvider) -> None:
    await socket.accept()
    provider.loaded = True
    await socket.send_json({"t": "ready"})
    await socket.send_json({"t": "status", "state": "ready"})
    active: dict[int, tuple[int, int]] = {}
    try:
        while True:
            async with asyncio.timeout(90):
                event = await socket.receive()
            if event["type"] == "websocket.disconnect":
                return
            frame = event.get("bytes")
            if frame is not None:
                if len(frame) < 3 or len(frame) > MAX_FRAME_BYTES or len(frame) % 2 == 0:
                    await socket.send_json({"t": "error", "code": "invalid_frame"})
                    continue
                ch = frame[0]
                if ch in active:
                    utterance_id, previous = active[ch]
                    size = min(previous + len(frame) - 1, MAX_UTTERANCE_BYTES)
                    active[ch] = (utterance_id, size)
                    if previous < PARTIAL_BYTES <= size:
                        await socket.send_json(
                            {
                                "t": "partial",
                                "ch": ch,
                                "id": utterance_id,
                                "stable": "",
                                "tail": LIVE_TEXT,
                            }
                        )
                continue
            try:
                command = StreamCommand.model_validate_json(event.get("text") or "")
            except ValidationError:
                await socket.send_json({"t": "error", "code": "invalid_command"})
                continue
            if command.t == "bye":
                await socket.close()
                return
            if command.ch is None or command.id is None:
                await socket.send_json({"t": "error", "code": "invalid_command"})
                continue
            if command.t == "start":
                active[command.ch] = (command.id, 0)
            elif (utterance := active.get(command.ch)) and utterance[0] == command.id:
                del active[command.ch]
                result = {"t": "drop", "ch": command.ch, "id": command.id}
                if utterance[1]:
                    result.update(t="final", text=LIVE_TEXT)
                await socket.send_json(result)
    except TimeoutError:
        await socket.close(code=1001)
    except WebSocketDisconnect:
        return
