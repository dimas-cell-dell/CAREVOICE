"""Bandingkan model STT pada token klinis: angka, nama obat, negasi, dan satuan.

WER total menyamarkan kesalahan yang paling berbahaya bagi catatan klinis. Skrip ini memanggil
`/transcribe` pada layanan loopback untuk WAV campuran Dataset-MedVoice-30, menormalisasi
angka lisan pada referensi dan hipotesis, lalu menghitung recall token per kategori.
"""

import argparse
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from time import perf_counter

import httpx

from app.api.schemas import TranscribeResult
from app.config import Settings
from app.core.numbers import normalize_spoken
from app.core.validate import DRUGS
from eval.run_eval30 import SPLIT, manifest, prepare_audio
from eval.run_stt import edit_distance, words

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {
    "angka": re.compile(r"^\d+(?:[.,/]\d+)*%?$"),
    "obat": DRUGS,
    "negasi": re.compile(r"^(?:tidak|tanpa|belum|bukan|tak)$"),
    "satuan": re.compile(r"^(?:mg|mcg|ml|kg|cm|mmhg|dl|persen|derajat|celsius)$"),
}


def tokens(text: str) -> list[str]:
    return re.findall(r"\d+(?:[.,/]\d+)*%?|[^\W\d_]+", normalize_spoken(text).casefold())


def clinical_recall(reference: list[str], hypothesis: list[str]) -> dict[str, tuple[int, int]]:
    found = Counter(hypothesis)
    output = {}
    for name, pattern in CATEGORIES.items():
        expected = Counter(token for token in reference if pattern.fullmatch(token))
        hits = sum(min(count, found[token]) for token, count in expected.items())
        output[name] = (hits, sum(expected.values()))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Bandingkan STT pada token klinis")
    parser.add_argument("--dataset", type=Path, default=ROOT.parent / "Dataset-MedVoice-30")
    parser.add_argument("--splits", nargs="+", default=["validation"])
    parser.add_argument("--audio-dir", type=Path, default=Path("D:/MedVoice-Tools/eval30-audio"))
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    rows = manifest(args.dataset)
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    selected = [case for case in sorted(split) if split[case] in args.splits]
    settings = Settings()  # type: ignore[call-arg]
    totals: Counter[str] = Counter()
    per_case = []
    with httpx.Client(
        base_url=f"http://127.0.0.1:{settings.api_host_port}/ai/v1",
        timeout=1150,
        trust_env=False,
        headers={"X-AI-Service-Key": settings.ai_service_key.get_secret_value()},
    ) as client:
        for case_id in selected:
            row = rows[case_id] | {"channels": ["mixed"]}
            recording = prepare_audio(row, args.dataset, args.audio_dir, settings.stt_ffmpeg)
            assert recording.mixed is not None
            begin = perf_counter()
            with (args.audio_dir / recording.mixed).open("rb") as handle:
                response = client.post(
                    "/transcribe", files={"file": (recording.mixed, handle)}, data={"mode": ""}
                )
            response.raise_for_status()
            seconds = perf_counter() - begin
            result = TranscribeResult.model_validate_json(response.content)
            hypothesis_text = " ".join(segment.text for segment in result.segments)
            reference_text = " ".join(
                segment["text"]
                for segment in json.loads(
                    (args.dataset / row["transcript"]).read_text(encoding="utf-8")
                )["segments"]
            )
            reference, hypothesis = tokens(reference_text), tokens(hypothesis_text)
            recall = clinical_recall(reference, hypothesis)
            errors = edit_distance(
                words(normalize_spoken(reference_text)), words(normalize_spoken(hypothesis_text))
            )
            totals.update(
                words=len(words(normalize_spoken(reference_text))),
                errors=errors,
                seconds=round(seconds * 1000),
                audio_ms=round(row["duration_seconds"] * 1000),
            )
            for name, (hits, count) in recall.items():
                totals.update({f"{name}_hit": hits, f"{name}_all": count})
            per_case.append(
                {
                    "id": case_id,
                    "seconds": round(seconds, 1),
                    "wer_norm": round(errors / max(1, len(reference)), 4),
                    "recall": {k: f"{h}/{n}" for k, (h, n) in recall.items()},
                }
            )
            print(json.dumps(per_case[-1], ensure_ascii=False), flush=True)
    summary = {
        "label": "suara sintesis TTS (eSpeak), audio campuran",
        "stt_model": settings.stt_model,
        "cases": len(per_case),
        "wer_norm": round(totals["errors"] / max(1, totals["words"]), 4),
        "realtime_factor": round(totals["seconds"] / max(1, totals["audio_ms"]), 3),
        **{
            f"recall_{name}": round(totals[f"{name}_hit"] / max(1, totals[f"{name}_all"]), 4)
            for name in CATEGORIES
        },
        **{f"count_{name}": totals[f"{name}_all"] for name in CATEGORIES},
        "per_case": per_case,
    }
    target = ROOT / "eval" / "reports" / f"{date.today().isoformat()}-{args.name}.json"
    target.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_case"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
