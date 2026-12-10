import argparse
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event, Thread
from time import perf_counter
from typing import Literal

import httpx
from pydantic import Field, TypeAdapter

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResult,
    AnalyzeSegment,
    Contract,
    Speaker,
    TranscribeResult,
)
from app.config import Settings
from eval.run_eval import Observation, load_gold, require_reviewed
from eval.run_stt import gpu_memory


class Recording(Contract):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")
    source: Literal["fiktif"]
    mixed: str | None = None
    dokter: str | None = None
    pasien: str | None = None


def channels(case: Recording, root: Path) -> list[tuple[Speaker, Path]]:
    selected: list[tuple[Speaker, str]]
    if case.mixed and case.dokter is None and case.pasien is None:
        selected = [("tidak_diketahui", case.mixed)]
    elif case.mixed is None and case.dokter and case.pasien:
        selected = [("dokter", case.dokter), ("pasien", case.pasien)]
    else:
        raise ValueError(f"Kanal rekaman tidak lengkap untuk {case.id}")
    sources: list[tuple[Speaker, Path]] = []
    for speaker, filename in selected:
        path = (root / filename).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Berkas rekaman berada di luar direktori input untuk {case.id}")
        sources.append((speaker, path))
    return sources


def measure(client: httpx.Client, case: Recording, root: Path, sample_gpu: bool) -> Observation:
    audio = channels(case, root)
    stop = Event()
    readings: list[int] = []

    def sample() -> None:
        while not stop.is_set():
            memory = gpu_memory()
            if memory is not None:
                readings.append(memory)
            stop.wait(0.25)

    monitor = Thread(target=sample, daemon=True) if sample_gpu else None
    if monitor is not None:
        monitor.start()
    try:
        segments: list[AnalyzeSegment] = []
        stt_models: set[str] = set()
        begin = perf_counter()
        for speaker, path in audio:
            with path.open("rb") as file:
                response = client.post(
                    "/transcribe", files={"file": (path.name, file)}, data={"mode": ""}
                )
            response.raise_for_status()
            result = TranscribeResult.model_validate_json(response.content)
            stt_models.add(result.model)
            segments.extend(
                AnalyzeSegment(
                    idx=segment.idx,
                    start_ms=segment.start_ms,
                    end_ms=segment.end_ms,
                    speaker=speaker,
                    text=segment.text,
                )
                for segment in result.segments
                if segment.text.strip()
            )
        transcribe = (perf_counter() - begin) * 1000
        segments.sort(key=lambda segment: (segment.start_ms, segment.end_ms))
        for index, segment in enumerate(segments):
            segment.idx = index
        if not segments:
            raise ValueError(f"Transkrip kosong untuk {case.id}")
        request = AnalyzeRequest(segments=segments)
        analysis_begin = perf_counter()
        response = client.post(
            "/analyze",
            content=request.model_dump_json(),
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        analysis = AnalyzeResult.model_validate_json(response.content)
        analyze_ms = (perf_counter() - analysis_begin) * 1000
    finally:
        stop.set()
        if monitor is not None:
            monitor.join()
    return Observation(
        id=case.id,
        transcript=" ".join(segment.text for segment in segments),
        result=analysis,
        latency_ms={"transcribe": transcribe, "analyze": analyze_ms},
        stt_models=sorted(stt_models),
        peak_vram_mib=max(readings, default=None),
    )


def write_observations(target: Path, rows: Sequence[Observation]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = TypeAdapter(list[Observation]).dump_json(list(rows), indent=2) + b"\n"
    with NamedTemporaryFile(dir=target.parent, prefix=".observations-", delete=False) as staged:
        source = Path(staged.name)
    try:
        source.write_bytes(payload)
        source.replace(target)
    finally:
        with suppress(FileNotFoundError):
            source.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ukur audio role-play fiktif pada layanan loopback"
    )
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--recordings", type=Path, required=True)
    parser.add_argument("--audio-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reviewed", action="store_true")
    parser.add_argument("--sample-gpu", action="store_true")
    args = parser.parse_args()
    gold = load_gold(args.gold)
    if args.reviewed:
        require_reviewed(gold)
    recordings = TypeAdapter(list[Recording]).validate_json(args.recordings.read_bytes())
    gold_ids = [case.id for case in gold]
    if (
        not gold_ids
        or sorted(gold_ids) != sorted(case.id for case in recordings)
        or len(set(gold_ids)) != len(gold_ids)
    ):
        parser.error("ID audio dan daftar emas harus unik dan sesuai")
    root = args.audio_dir.resolve(strict=True)
    settings = Settings()  # type: ignore[call-arg]
    if settings.ai_provider != "local":
        parser.error("Gunakan AI_PROVIDER=local")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{settings.api_host_port}/ai/v1",
        timeout=1150,
        trust_env=False,
        headers={"X-AI-Service-Key": settings.ai_service_key.get_secret_value()},
    ) as client:
        rows = []
        for case in recordings:
            rows.append(measure(client, case, root, args.sample_gpu))
            print(f"Selesai mengukur {case.id}", flush=True)
    write_observations(args.output, rows)


if __name__ == "__main__":
    main()
