import argparse
import json
import re
import subprocess
import wave
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from threading import Event, Thread
from time import perf_counter

from rapidfuzz.distance import Levenshtein

from app.config import Settings
from app.core.stt import STTEngine


def edit_distance(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    # Levenshtein biaya satuan; implementasi C rapidfuzz setara dengan DP sebelumnya.
    return int(Levenshtein.distance(reference, hypothesis))


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def gpu_memory() -> int | None:
    with suppress(OSError, subprocess.SubprocessError, ValueError, IndexError):
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits", "-i", "0"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return int(result.stdout.splitlines()[0])
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark STT dengan WAV dan referensi fiktif")
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    audio = Path(args.audio)
    reference = words(Path(args.reference).read_text(encoding="utf-8-sig"))
    if not reference:
        parser.error("Transkrip referensi kosong")
    with wave.open(str(audio), "rb") as wav:
        seconds = wav.getnframes() / wav.getframerate()
    if seconds <= 0:
        parser.error("Audio kosong")

    settings = Settings()  # type: ignore[call-arg]
    engine = STTEngine(settings)
    baseline = gpu_memory() if settings.stt_device == "cuda" else None
    stop = Event()
    readings: list[int] = []

    def sample() -> None:
        while not stop.is_set():
            value = gpu_memory()
            if value is not None:
                readings.append(value)
            stop.wait(0.25)

    watcher = Thread(target=sample, daemon=True) if baseline is not None else None
    if watcher is not None:
        watcher.start()
    try:
        start = perf_counter()
        result = engine.transcribe(audio.read_bytes(), "")
        runtime = perf_counter() - start
    finally:
        stop.set()
        if watcher is not None:
            watcher.join()
        engine.unload()

    hypothesis = words(" ".join(segment.text for segment in result.segments))
    ref_text = " ".join(reference)
    peak = max(readings, default=None)
    report = {
        "label": "fiktif",
        "model": result.model,
        "device": settings.stt_device,
        "compute_type": settings.stt_compute_type,
        "audio_seconds": round(seconds, 3),
        "cold_runtime_seconds": round(runtime, 3),
        "cold_rtf": round(runtime / seconds, 4),
        "wer": round(edit_distance(reference, hypothesis) / len(reference), 4),
        "cer": round(edit_distance(ref_text, " ".join(hypothesis)) / len(ref_text), 4),
        "segment_count": len(result.segments),
        "device_vram_baseline_mib": baseline,
        "device_vram_peak_mib": peak,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
