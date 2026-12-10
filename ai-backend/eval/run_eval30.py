"""Jalankan dan nilai Dataset-MedVoice-30 per split melalui layanan AI loopback.

Mode `audio` mengirim WAV ke `/transcribe` lalu `/analyze`. Mode `text` mengirim transkrip
referensi langsung ke `/analyze` sehingga kesalahan ekstraksi terpisah dari kesalahan STT.
Label kanal mengikuti manifest: audio campuran diberi penutur `tidak_diketahui`.
"""

import argparse
import json
import subprocess
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx
from pydantic import TypeAdapter

from app.api.schemas import AnalyzeRequest, AnalyzeResult, AnalyzeSegment, Speaker
from app.config import Settings
from eval.capture_local import Recording, measure, write_observations
from eval.run_eval import GoldCase, Observation, load_gold, score

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "eval" / "datasets" / "gold30_draft.json"
SPLIT = ROOT / "eval" / "datasets" / "split30.json"
LABEL = "draf, belum ditinjau klinisi; suara sintesis TTS"


def manifest(dataset: Path) -> dict[str, dict[str, Any]]:
    rows = (dataset / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    return {row["id"]: row for row in map(json.loads, rows)}


def prepare_audio(row: dict[str, Any], dataset: Path, target: Path, ffmpeg: str) -> Recording:
    # Kanal stereo dipisah menjadi dua WAV mono agar pipeline dua kanal dapat diuji.
    target.mkdir(parents=True, exist_ok=True)
    source = dataset / row["audio"]
    if row["channels"] == ["mixed"]:
        mixed = target / f"{row['id']}.wav"
        if not mixed.is_file():
            subprocess.run(
                [ffmpeg, "-v", "error", "-y", "-i", str(source), "-c:a", "pcm_s16le", str(mixed)],
                check=True,
            )
        return Recording(id=row["id"], source="fiktif", mixed=mixed.name)
    names = {}
    for channel, role in enumerate(("dokter", "pasien")):
        output = target / f"{row['id']}-{role}.wav"
        if not output.is_file():
            subprocess.run(
                [
                    ffmpeg,
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(source),
                    "-af",
                    f"pan=mono|c0=c{channel}",
                    "-c:a",
                    "pcm_s16le",
                    str(output),
                ],
                check=True,
            )
        names[role] = output.name
    return Recording(id=row["id"], source="fiktif", **names)


def text_observation(client: httpx.Client, row: dict[str, Any], dataset: Path) -> Observation:
    reference = json.loads((dataset / row["transcript"]).read_text(encoding="utf-8"))["segments"]
    mixed = row["channels"] == ["mixed"]
    segments = []
    for segment in reference:
        speaker: Speaker = "tidak_diketahui" if mixed else segment["speaker"]
        segments.append(AnalyzeSegment.model_validate(segment | {"speaker": speaker}))
    request = AnalyzeRequest(segments=segments)
    begin = perf_counter()
    response = client.post(
        "/analyze", content=request.model_dump_json(), headers={"Content-Type": "application/json"}
    )
    response.raise_for_status()
    elapsed = (perf_counter() - begin) * 1000
    return Observation(
        id=row["id"],
        transcript=" ".join(segment.text for segment in segments),
        result=AnalyzeResult.model_validate_json(response.content),
        latency_ms={"analyze": elapsed},
        stt_models=["referensi"],
    )


def grouped(gold: list[GoldCase], rows: list[Observation], key: dict[str, str]) -> dict[str, Any]:
    groups: dict[str, list[str]] = {}
    for case in gold:
        groups.setdefault(key[case.id], []).append(case.id)
    observed = {row.id: row for row in rows}
    output = {}
    for name, ids in sorted(groups.items()):
        subset = [case for case in gold if case.id in ids]
        metrics = score(subset, [observed[case_id] for case_id in ids])
        output[name] = {k: v for k, v in metrics.items() if not isinstance(v, (dict, list))}
    return output


def report(
    gold: list[GoldCase], rows: list[Observation], meta: dict[str, Any], target: Path
) -> dict[str, Any]:
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    specialty: dict[str, str] = {case.id: case.specialty for case in gold}
    channel = {case_id: meta["channels"].get(case_id, "?") for case_id in specialty}
    overall = score(gold, rows)
    payload = {
        "label": LABEL,
        **{k: v for k, v in meta.items() if k != "channels"},
        "models": sorted({row.result.model for row in rows}),
        "stt_models": sorted({model for row in rows for model in row.stt_models}),
        "prompt_versions": sorted({row.result.prompt_version for row in rows}),
        "manual_cases": sorted(row.id for row in rows if row.result.manual),
        "metrics": overall,
        "by_split": grouped(gold, rows, split),
        "by_specialty": grouped(gold, rows, specialty),
        "by_channel": grouped(gold, rows, channel),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.with_suffix(".json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    keys = [k for k, v in overall.items() if not isinstance(v, (dict, list))]
    lines = [
        f"# Evaluasi Dataset-MedVoice-30 — {meta['name']}",
        "",
        f"> Label: **{LABEL}**. Mode `{meta['mode']}`, split {', '.join(meta['splits'])}, "
        f"{len(rows)} kasus.",
        "",
        f"- Model LLM: {', '.join(payload['models'])}",
        f"- Model STT: {', '.join(payload['stt_models'])}",
        f"- Hash prompt: {', '.join(v[:12] for v in payload['prompt_versions'])}",
        f"- Kasus jatuh ke mode manual: {len(payload['manual_cases'])}",
        f"- Observasi: `{meta['observations']}`",
        f"- Perintah: `{meta['command']}`",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Semua | " + " | ".join(payload["by_split"]) + " |",
        "| --- | --- | " + " | ".join("---" for _ in payload["by_split"]) + " |",
    ]

    def cell(value: object) -> str:
        if value is None:
            return "-"
        return f"{value:.3f}" if isinstance(value, float) else str(value)

    for key in keys:
        values = [cell(group.get(key)) for group in payload["by_split"].values()]
        lines.append(f"| `{key}` | {cell(overall[key])} | " + " | ".join(values) + " |")
    for title, name in (("Per spesialisasi", "by_specialty"), ("Per kanal", "by_channel")):
        groups = payload[name]
        lines += ["", f"## {title}", "", "| Metrik | " + " | ".join(groups) + " |"]
        lines.append("| --- | " + " | ".join("---" for _ in groups) + " |")
        for key in keys:
            if key.startswith(("item_", "omission", "soap", "wer", "cer")):
                lines.append(
                    f"| `{key}` | " + " | ".join(cell(g.get(key)) for g in groups.values()) + " |"
                )
    strict, norm = overall["items_by_field"], overall.get("fields_norm", {})
    if isinstance(strict, dict) and isinstance(norm, dict):
        lines += [
            "",
            "## Butir per bidang",
            "",
            "| Bidang | Presisi ketat | Recall ketat | Presisi norm | Recall norm |",
            "| --- | --- | --- | --- | --- |",
        ]
        for field in sorted(set(strict) | set(norm)):
            left, right = strict.get(field, {}), norm.get(field, {})
            lines.append(
                f"| {field} | {cell(left.get('precision'))} | {cell(left.get('recall'))} "
                f"| {cell(right.get('precision'))} | {cell(right.get('recall'))} |"
            )
    latency = overall["latency_ms"]
    if isinstance(latency, dict) and latency:
        lines += ["", "## Latensi (ms)", "", "| Tahap | p50 | p95 |", "| --- | --- | --- |"]
        for stage, values in latency.items():
            lines.append(f"| {stage} | {values['p50']:.0f} | {values['p95']:.0f} |")
    target.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluasi Dataset-MedVoice-30 per split")
    parser.add_argument("--dataset", type=Path, default=ROOT.parent / "Dataset-MedVoice-30")
    parser.add_argument("--splits", nargs="+", default=["train", "validation"])
    parser.add_argument("--ids", nargs="*", default=[])
    parser.add_argument("--mode", choices=["audio", "text"], default="text")
    parser.add_argument("--name", required=True)
    parser.add_argument("--runs", type=Path, default=Path("D:/MedVoice-Tools/eval30-runs"))
    parser.add_argument("--audio-dir", type=Path, default=Path("D:/MedVoice-Tools/eval30-audio"))
    parser.add_argument("--score-only", type=Path, help="Nilai ulang observasi yang sudah ada")
    parser.add_argument("--sample-gpu", action="store_true")
    args = parser.parse_args()

    rows = manifest(args.dataset)
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    if "test" in args.splits and not args.score_only:
        print("PERINGATAN: split test hanya untuk kandidat final; catat di laporan.", flush=True)
    selected = [
        case_id
        for case_id in sorted(split)
        if split[case_id] in args.splits and (not args.ids or case_id in args.ids)
    ]
    gold = [case for case in load_gold(GOLD) if case.id in selected]
    observations_path = args.runs / args.name / "observations.json"
    if args.score_only:
        observations_path = args.score_only
        observed = TypeAdapter(list[Observation]).validate_json(args.score_only.read_bytes())
        keep = {row.id for row in observed}
        gold = [case for case in gold if case.id in keep]
        observed = [row for row in observed if row.id in {case.id for case in gold}]
    else:
        settings = Settings()  # type: ignore[call-arg]
        observed = []
        with httpx.Client(
            base_url=f"http://127.0.0.1:{settings.api_host_port}/ai/v1",
            timeout=1150,
            trust_env=False,
            headers={"X-AI-Service-Key": settings.ai_service_key.get_secret_value()},
        ) as client:
            for case_id in selected:
                row = rows[case_id]
                if args.mode == "text":
                    observed.append(text_observation(client, row, args.dataset))
                else:
                    recording = prepare_audio(
                        row, args.dataset, args.audio_dir, settings.stt_ffmpeg
                    )
                    observed.append(
                        measure(client, recording, args.audio_dir.resolve(), args.sample_gpu)
                    )
                print(f"Selesai {case_id}", flush=True)
                write_observations(observations_path, observed)
    observed = [
        row.model_copy(update={"mixed_channel": rows[row.id]["channels"] == ["mixed"]})
        for row in observed
    ]
    meta = {
        "name": args.name,
        "date": date.today().isoformat(),
        "mode": args.mode,
        "splits": args.splits,
        "observations": str(observations_path),
        "command": "python -m eval.run_eval30 "
        + " ".join(
            part
            for part in (
                f"--mode {args.mode}",
                "--splits " + " ".join(args.splits),
                f"--name {args.name}",
                f"--score-only {args.score_only}" if args.score_only else "",
            )
            if part
        ),
        "channels": {
            case_id: "campuran" if rows[case_id]["channels"] == ["mixed"] else "dua_kanal"
            for case_id in rows
        },
    }
    target = ROOT / "eval" / "reports" / f"{meta['date']}-{args.name}"
    payload = report(gold, observed, meta, target)
    metrics = payload["metrics"]
    print(
        json.dumps(
            {k: v for k, v in metrics.items() if not isinstance(v, (dict, list))},
            indent=1,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
