import argparse
import asyncio
import json
import wave
from pathlib import Path
from time import perf_counter

from websockets.asyncio.client import connect

from app.config import Settings


async def measure(path: Path, port: int, key: str) -> dict[str, object]:
    with wave.open(str(path), "rb") as source:
        if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Gunakan WAV fiktif PCM 16-bit mono 16 kHz")
        duration = source.getnframes() / source.getframerate()
        if not 1 <= duration <= 14:
            raise ValueError("Gunakan satu ucapan fiktif berdurasi 1 sampai 14 detik")
        frames = [source.readframes(1600) for _ in range(0, source.getnframes(), 1600)]
    async with connect(
        f"ws://127.0.0.1:{port}/ai/v1/stream",
        additional_headers={"X-AI-Service-Key": key},
        proxy=None,
        open_timeout=10,
    ) as socket:
        ready = json.loads(await socket.recv())
        if ready.get("t") != "ready":
            raise ValueError("WebSocket tidak siap")
        first_partial: float | None = None
        last_stable = ""
        partials = 0
        start = perf_counter()
        ended = asyncio.Event()
        end_at = 0.0

        async def send() -> None:
            nonlocal end_at
            await socket.send('{"t":"start","ch":0,"id":1}')
            for index, frame in enumerate(frames, start=1):
                await asyncio.sleep(max(0, start + index * 0.1 - perf_counter()))
                await socket.send(b"\0" + frame)
            end_at = perf_counter()
            ended.set()
            await socket.send('{"t":"end","ch":0,"id":1}')

        async def receive() -> tuple[float, int]:
            nonlocal first_partial, partials, last_stable
            async with asyncio.timeout(duration + 40):
                while True:
                    event = json.loads(await socket.recv())
                    elapsed = perf_counter()
                    if event.get("t") == "partial":
                        part = event["stable"]
                        if last_stable and not part.startswith(last_stable):
                            raise ValueError("Awalan stabil berubah selama ucapan")
                        last_stable = part
                        partials += 1
                        if first_partial is None:
                            first_partial = elapsed - start
                    if event.get("t") == "final":
                        if last_stable and not event["text"].startswith(last_stable):
                            raise ValueError("Teks akhir kehilangan awalan stabil")
                        await ended.wait()
                        return elapsed - end_at, len(event["text"].split())
                    if event.get("t") in {"drop", "error"}:
                        raise ValueError(
                            f"Pratinjau berhenti dengan {event.get('code', event['t'])}"
                        )

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(send())
            final = tasks.create_task(receive())
        final_seconds, final_words = final.result()
        await socket.send('{"t":"bye"}')
    return {
        "source": "fiktif",
        "duration_seconds": round(duration, 3),
        "partial_count": partials,
        "first_partial_seconds": round(first_partial, 3) if first_partial is not None else None,
        "final_seconds_after_end": round(final_seconds, 3),
        "final_words": final_words,
        "stable_words": len(last_stable.split()),
        "meets_target": first_partial is not None and first_partial < 1.5 and final_seconds < 1.5,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ukur WebSocket pratinjau dengan audio fiktif")
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    settings = Settings()  # type: ignore[call-arg]
    if settings.ai_provider != "local":
        parser.error("Gunakan AI_PROVIDER=local")
    report = asyncio.run(
        measure(args.audio, settings.api_host_port, settings.ai_service_key.get_secret_value())
    )
    report["stt_model"] = settings.stt_model
    args.report.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(report, indent=2, ensure_ascii=False)
    args.report.write_text(raw + "\n", encoding="utf-8")
    print(raw)
    if not report["partial_count"] or not report["final_words"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
