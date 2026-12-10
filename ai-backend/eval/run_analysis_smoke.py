import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen

from pydantic import TypeAdapter

from app.api.schemas import AnalyzeRequest, AnalyzeResult, AnalyzeSegment, ClinicalField, Contract
from app.config import Settings
from app.core.analyze import PROMPT_VERSIONS
from app.core.validate import UNSUPPORTED_FACTS, normalize, omissions


class Scenario(Contract):
    id: str
    mixed: bool
    clinical_reviewed: bool
    segments: list[AnalyzeSegment]
    anchors: list[tuple[ClinicalField, str]]
    omission_probe: str


def main() -> None:
    parser = argparse.ArgumentParser(description="Uji skenario fiktif melalui API analisis lokal")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument(
        "--scenario", action="append", default=[], help="ID skenario untuk uji fokus"
    )
    args = parser.parse_args()
    settings = Settings()  # type: ignore[call-arg]
    if settings.ai_provider != "local" or settings.analysis_provider != "ollama":
        parser.error("Gunakan AI_PROVIDER=local dan ANALYSIS_PROVIDER=ollama")
    fixture = Path(__file__).parent / "datasets" / "scenarios_fiktif.json"
    scenarios = TypeAdapter(list[Scenario]).validate_json(fixture.read_bytes())
    if args.scenario:
        selected = set(args.scenario)
        scenarios = [scenario for scenario in scenarios if scenario.id in selected]
        if {scenario.id for scenario in scenarios} != selected:
            parser.error("ID skenario tidak ditemukan")
    reports = []
    for scenario in scenarios:
        request = Request(
            f"http://127.0.0.1:{settings.api_host_port}/ai/v1/analyze",
            data=AnalyzeRequest(segments=scenario.segments).model_dump_json().encode(),
            headers={
                "Content-Type": "application/json",
                "X-AI-Service-Key": settings.ai_service_key.get_secret_value(),
            },
        )
        start = perf_counter()
        with urlopen(request, timeout=1100) as response:
            result = AnalyzeResult.model_validate_json(response.read())
        usable = [
            item
            for item in result.items
            if item.verdict != "ditolak"
            and item.evidence
            and not set(item.reasons) & UNSUPPORTED_FACTS
        ]
        anchors = [
            {
                "field": field,
                "anchor": anchor,
                "present": any(
                    item.field == field and anchor.casefold() in item.teks.casefold()
                    for item in usable
                ),
                "observations": [
                    {
                        "field": item.field,
                        "status": item.status,
                        "segment_idxs": item.segment_idxs,
                        "reasons": item.reasons,
                    }
                    for item in result.items
                    if anchor.casefold() in (item.teks + " " + item.evidence).casefold()
                ],
            }
            for field, anchor in scenario.anchors
        ]
        evidence_is_linked = all(
            row.text == "Tidak disebutkan"
            if not row.evidence_item_indexes
            else all(
                0 <= index < len(result.items)
                and result.items[index].verdict != "ditolak"
                and bool(result.items[index].evidence)
                for index in row.evidence_item_indexes
            )
            for row in result.soap
        )
        evidenced_count = sum(bool(row.evidence_item_indexes) for row in result.soap)
        source = {segment.idx: segment.text for segment in scenario.segments}
        quotes_valid = all(
            item.evidence in " ".join(source.get(idx, "") for idx in item.segment_idxs)
            for item in usable
        )
        speaker_valid = not scenario.mixed or all(
            item.status != "dinyatakan_dokter" for item in usable
        )
        probe = normalize(scenario.omission_probe)
        without_probe = [
            item for item in result.items if f" {probe} " not in f" {normalize(item.evidence)} "
        ]
        detected_probe = any(
            normalize(entry.mention) == probe
            for entry in omissions(without_probe, scenario.segments)
        )
        report = {
            "scenario": scenario.id,
            "clinical_reviewed": scenario.clinical_reviewed,
            "model": result.model,
            "prompt_version": result.prompt_version,
            "seconds": round(perf_counter() - start, 3),
            "manual": result.manual,
            "attempts": result.attempts,
            "items": len(result.items),
            "verdicts": Counter(item.verdict for item in result.items),
            "review_reasons": Counter(reason for item in result.items for reason in item.reasons),
            "missed": len(result.missed),
            "omission_probe": {"mention": scenario.omission_probe, "detected": detected_probe},
            "soap_evidenced": evidenced_count,
            "soap_links_valid": evidence_is_linked,
            "quotes_valid": quotes_valid,
            "speaker_valid": speaker_valid,
            "anchors": anchors,
            "passed": (
                not result.manual
                and evidence_is_linked
                and evidenced_count > 0
                and result.prompt_version in PROMPT_VERSIONS.values()
                and quotes_valid
                and speaker_valid
                and detected_probe
                and all(anchor["present"] for anchor in anchors)
            ),
        }
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not all(report["passed"] for report in reports):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
