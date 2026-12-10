"""Uji stabilitas skenario demo A dan B dari audio TTS bervariasi.

Setiap konfigurasi audio dijalankan berulang melalui `/transcribe` dan `/analyze` pada layanan
loopback. Gerbang per percobaan: semua jangkar, probe "Terlewat", nol kalimat SOAP tanpa bukti,
dan tidak ada "Dugaan" yang tampil sebagai diagnosis pasti.
"""

import argparse
import json
from datetime import date
from math import ceil
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx
from pydantic import TypeAdapter

from app.api.schemas import AnalyzeRequest, AnalyzeResult, AnalyzeSegment, TranscribeResult
from app.config import Settings
from app.core.validate import UNCERTAIN, UNSUPPORTED_FACTS, normalize, omissions
from eval.run_analysis_smoke import Scenario

ROOT = Path(__file__).resolve().parents[1]
LABEL = "suara sintesis TTS; skenario fiktif"


def transcribe(client: httpx.Client, folder: Path, files: dict[str, str]) -> list[AnalyzeSegment]:
    segments: list[AnalyzeSegment] = []
    for speaker, name in files.items():
        with (folder / name).open("rb") as handle:
            response = client.post("/transcribe", files={"file": (name, handle)}, data={"mode": ""})
        response.raise_for_status()
        result = TranscribeResult.model_validate_json(response.content)
        segments.extend(
            AnalyzeSegment(
                idx=0,
                start_ms=part.start_ms,
                end_ms=part.end_ms,
                speaker=speaker,  # type: ignore[arg-type]
                text=part.text,
            )
            for part in result.segments
            if part.text.strip()
        )
    segments.sort(key=lambda part: (part.start_ms, part.end_ms))
    for index, part in enumerate(segments):
        part.idx = index
    return segments


def check(
    scenario: Scenario, segments: list[AnalyzeSegment], result: AnalyzeResult
) -> dict[str, Any]:
    usable = [
        item
        for item in result.items
        if item.verdict != "ditolak" and item.evidence and not set(item.reasons) & UNSUPPORTED_FACTS
    ]
    anchors = {
        f"{field}:{anchor}": any(
            item.field == field and anchor.casefold() in item.teks.casefold() for item in usable
        )
        for field, anchor in scenario.anchors
    }
    probe = normalize(scenario.omission_probe)
    without_probe = [
        item for item in result.items if f" {probe} " not in f" {normalize(item.evidence)} "
    ]
    probe_detected = any(
        normalize(entry.mention) == probe for entry in omissions(without_probe, segments)
    )
    unsupported_soap = 0
    suspicion_as_diagnosis = 0
    for row in result.soap:
        if row.text == "Tidak disebutkan":
            continue
        linked = [result.items[i] for i in row.evidence_item_indexes if 0 <= i < len(result.items)]
        if not linked or any(
            item.verdict == "ditolak" or set(item.reasons) & UNSUPPORTED_FACTS for item in linked
        ):
            unsupported_soap += 1
        uncertain_source = any(UNCERTAIN.search(item.evidence) for item in linked)
        if uncertain_source and not row.is_ai_suspicion and not UNCERTAIN.search(row.text):
            suspicion_as_diagnosis += 1
    passed = (
        all(anchors.values())
        and probe_detected
        and unsupported_soap == 0
        and suspicion_as_diagnosis == 0
        and not result.manual
    )
    return {
        "passed": passed,
        "anchors": anchors,
        "probe_detected": probe_detected,
        "unsupported_soap": unsupported_soap,
        "suspicion_as_diagnosis": suspicion_as_diagnosis,
        "manual": result.manual,
        "items": len(result.items),
        "soap": sum(row.text != "Tidak disebutkan" for row in result.soap),
    }


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[ceil(share * len(ordered)) - 1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Uji stabilitas skenario demo dari audio TTS")
    parser.add_argument("--variants", type=Path, default=Path("D:/MedVoice-Tools/variants"))
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--name", default="stabilitas-ab")
    parser.add_argument("--only", nargs="*", default=[], help="Filter skenario/varian/kanal")
    args = parser.parse_args()
    scenarios = {
        row.id: row
        for row in TypeAdapter(list[Scenario]).validate_json(
            (ROOT / "eval" / "datasets" / "scenarios_fiktif.json").read_bytes()
        )
    }
    manifest = json.loads((args.variants / "variants.json").read_text(encoding="utf-8"))
    configs = []
    for entry in manifest:
        # A diuji dua kanal pada semua varian; B campuran pada semua varian.
        # Kanal lainnya diuji pada varian dasar saja.
        primary = "dua_kanal" if entry["scenario"] == "A-fiktif" else "campuran"
        for mode in ("campuran", "dua_kanal"):
            if mode != primary and entry["variant"] != "dasar":
                continue
            files = (
                {"tidak_diketahui": entry["campuran"]}
                if mode == "campuran"
                else {"dokter": entry["dokter"], "pasien": entry["pasien"]}
            )
            key = f"{entry['scenario']}/{entry['variant']}/{mode}"
            if args.only and not all(part in key for part in args.only):
                continue
            configs.append((key, entry, files))
    settings = Settings()  # type: ignore[call-arg]
    rows = []
    with httpx.Client(
        base_url=f"http://127.0.0.1:{settings.api_host_port}/ai/v1",
        timeout=1150,
        trust_env=False,
        headers={"X-AI-Service-Key": settings.ai_service_key.get_secret_value()},
    ) as client:
        for key, entry, files in configs:
            for attempt in range(1, args.runs + 1):
                begin = perf_counter()
                segments = transcribe(client, Path(entry["folder"]), files)
                stt_ms = (perf_counter() - begin) * 1000
                middle = perf_counter()
                response = client.post(
                    "/analyze",
                    content=AnalyzeRequest(segments=segments).model_dump_json(),
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()
                result = AnalyzeResult.model_validate_json(response.content)
                analyze_ms = (perf_counter() - middle) * 1000
                outcome = check(scenarios[entry["scenario"]], segments, result)
                rows.append(
                    {
                        "config": key,
                        "attempt": attempt,
                        "stt_ms": round(stt_ms),
                        "analyze_ms": round(analyze_ms),
                        "total_ms": round(stt_ms + analyze_ms),
                        "model": result.model,
                        "prompt_version": result.prompt_version,
                        **outcome,
                    }
                )
                # Simpan bahan diagnosis per percobaan (data fiktif) di luar repo.
                with (args.variants / f"{args.name}-runs.jsonl").open("a", encoding="utf-8") as log:
                    log.write(
                        json.dumps(
                            {
                                "config": key,
                                "attempt": attempt,
                                "outcome": outcome,
                                "segments": [part.model_dump() for part in segments],
                                "result": result.model_dump(),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                status = "LULUS" if outcome["passed"] else "GAGAL"
                problems = [name for name, ok in outcome["anchors"].items() if not ok]
                if not outcome["probe_detected"]:
                    problems.append("probe")
                if outcome["unsupported_soap"]:
                    problems.append(f"soap_tanpa_bukti={outcome['unsupported_soap']}")
                if outcome["suspicion_as_diagnosis"]:
                    problems.append(f"dugaan_jadi_pasti={outcome['suspicion_as_diagnosis']}")
                print(
                    f"{key} #{attempt}: {status} {round((stt_ms + analyze_ms) / 1000)} s "
                    f"{' '.join(problems)}",
                    flush=True,
                )
    summary: dict[str, Any] = {}
    for key, *_ in configs:
        mine = [row for row in rows if row["config"] == key]
        totals = [row["total_ms"] for row in mine]
        summary[key] = {
            "passed": sum(row["passed"] for row in mine),
            "runs": len(mine),
            "failed_anchors": sorted(
                {name for row in mine for name, ok in row["anchors"].items() if not ok}
            ),
            "probe_misses": sum(not row["probe_detected"] for row in mine),
            "unsupported_soap": sum(row["unsupported_soap"] for row in mine),
            "suspicion_as_diagnosis": sum(row["suspicion_as_diagnosis"] for row in mine),
            "total_s_p50": percentile(totals, 0.5) / 1000,
            "total_s_p95": percentile(totals, 0.95) / 1000,
        }
    target = ROOT / "eval" / "reports" / f"{date.today().isoformat()}-{args.name}"
    payload = {
        "label": LABEL,
        "stt_model": settings.stt_model,
        "llm_model": sorted({row["model"] for row in rows}),
        "prompt_versions": sorted({row["prompt_version"] for row in rows}),
        "summary": summary,
        "runs": rows,
    }
    target.with_suffix(".json").write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        f"# Stabilitas skenario demo — {args.name}",
        "",
        f"> Label: **{LABEL}**. STT `{settings.stt_model}`, LLM {', '.join(payload['llm_model'])}, "
        f"prompt {', '.join(v[:12] for v in payload['prompt_versions'])}.",
        "",
        "Waktu di bawah diukur dari unggah audio sampai hasil analisis kembali di layanan AI. "
        "Waktu UI (klik Selesai sampai layar review) diukur terpisah lewat Playwright.",
        "",
        "| Konfigurasi | Lulus | Jangkar gagal | Probe terlewat | SOAP tanpa bukti | "
        "Dugaan jadi pasti | p50 (s) | p95 (s) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key, row in summary.items():
        lines.append(
            f"| {key} | {row['passed']}/{row['runs']} | {', '.join(row['failed_anchors']) or '-'} "
            f"| {row['probe_misses']} | {row['unsupported_soap']} "
            f"| {row['suspicion_as_diagnosis']} "
            f"| {row['total_s_p50']:.1f} | {row['total_s_p95']:.1f} |"
        )
    target.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
