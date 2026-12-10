import argparse
import json
import re
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path
from time import perf_counter
from typing import Literal

from pydantic import Field, TypeAdapter, field_validator
from rapidfuzz.fuzz import partial_ratio, ratio, token_set_ratio

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResult,
    AnalyzeSegment,
    ClinicalField,
    CodeSystem,
    Contract,
    ItemStatus,
)
from app.core.fake import FakeProvider
from app.core.numbers import normalize_spoken
from app.core.validate import ALIASES, UNSUPPORTED_FACTS, normalize
from eval.run_stt import edit_distance, words


class GoldItem(Contract):
    field: ClinicalField
    status: ItemStatus
    text: str = Field(min_length=1)
    evidence: str = Field(min_length=1)


class GoldCode(Contract):
    item_index: int = Field(ge=0)
    system: CodeSystem
    code: str = Field(min_length=1)


class GoldCase(Contract):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    specialty: Literal["penyakit_dalam", "anak", "saraf"]
    transcript: str = Field(min_length=1)
    duration_seconds: float = Field(gt=0)
    consent_id: str = ""
    doctor_review_id: str = ""
    coder_review_id: str = ""
    items: list[GoldItem]
    codes: list[GoldCode]
    omitted_mentions: list[str]

    @field_validator("specialty", mode="before")
    @classmethod
    def legacy_specialty(cls, value: object) -> object:
        # Nilai lama dari prompt Fase 5 diterima sebagai alias dataset saraf.
        return "saraf" if value == "saraf_jantung" else value


def load_gold(path: Path) -> list[GoldCase]:
    # Berkas emas boleh berupa daftar lama atau objek dengan metadata dan `cases`.
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload["cases"] if isinstance(payload, dict) else payload
    return TypeAdapter(list[GoldCase]).validate_python(rows)


class Observation(Contract):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    transcript: str
    result: AnalyzeResult
    latency_ms: dict[str, float] = Field(default_factory=dict)
    stt_models: list[str] = Field(default_factory=list)
    peak_vram_mib: int | None = Field(default=None, ge=0)
    unsupported_soap_indexes: list[int] | None = None
    # Audio satu kanal: pipeline tidak dapat membedakan dokter dan pasien.
    mixed_channel: bool = False


def fraction(top: int, bottom: int) -> float | None:
    return top / bottom if bottom else None


def match_items(gold: GoldCase, observed: Observation) -> dict[int, int]:
    options = []
    for offset, item in enumerate(observed.result.items):
        if item.verdict == "ditolak" or UNSUPPORTED_FACTS.intersection(item.reasons):
            continue
        for index, expected in enumerate(gold.items):
            if (item.field, item.status) != (expected.field, expected.status):
                continue
            quote = normalize(expected.evidence)
            actual_quote = normalize(item.evidence)
            if f" {quote} " not in f" {actual_quote} ":
                continue
            similarity = ratio(normalize(expected.text), normalize(item.teks))
            if similarity >= 90:
                options.append((-similarity, index, offset))
    matched: dict[int, int] = {}
    assigned: set[int] = set()
    for _, expected_index, observed_index in sorted(options):
        if expected_index not in matched and observed_index not in assigned:
            matched[expected_index] = observed_index
            assigned.add(observed_index)
    return matched


SPEAKER_STATUSES = {"dinyatakan_dokter", "dilaporkan_pasien"}


def canonical(text: str) -> str:
    # Bentuk pembanding ternormalisasi: angka lisan menjadi digit dan sinonim validator.
    lowered = re.sub(r"\btekanan darah\b", "tensi", normalize_spoken(text).casefold())
    return " ".join(ALIASES.get(word, word) for word in normalize(lowered).split())


def match_items_normalized(
    gold: GoldCase, observed: Observation, relaxed: list[int] | None = None
) -> dict[int, int]:
    # Pelengkap metrik ketat; metrik ketat tetap dilaporkan tanpa perubahan.
    options = []
    for offset, item in enumerate(observed.result.items):
        if item.verdict == "ditolak" or UNSUPPORTED_FACTS.intersection(item.reasons):
            continue
        actual_quote = canonical(item.evidence)
        actual_text = canonical(item.teks)
        for index, expected in enumerate(gold.items):
            if item.field != expected.field:
                continue
            speaker_only = {item.status, expected.status} == SPEAKER_STATUSES
            if item.status != expected.status and not (observed.mixed_channel and speaker_only):
                continue
            quote = partial_ratio(canonical(expected.evidence), actual_quote)
            text = token_set_ratio(canonical(expected.text), actual_text)
            if quote >= 85 and text >= 80:
                options.append((-(quote + text), index, offset, item.status != expected.status))
    matched: dict[int, int] = {}
    assigned: set[int] = set()
    for _, expected_index, observed_index, speaker_relaxed in sorted(options):
        if expected_index not in matched and observed_index not in assigned:
            matched[expected_index] = observed_index
            assigned.add(observed_index)
            if speaker_relaxed and relaxed is not None:
                relaxed.append(expected_index)
    return matched


def credible_soap(observed: Observation, index: int) -> bool:
    sentence = observed.result.soap[index]
    if not sentence.evidence_item_indexes:
        return False
    items = observed.result.items
    # Layanan menormalisasi angka lisan sebelum analisis; bukti verbatim terhadap salah satu
    # bentuk transkrip itu.
    transcripts = (
        f" {normalize(observed.transcript)} ",
        f" {normalize(normalize_spoken(observed.transcript))} ",
    )
    for link in sentence.evidence_item_indexes:
        if not 0 <= link < len(items):
            return False
        item = items[link]
        if (
            item.verdict == "ditolak"
            or not normalize(item.evidence)
            or UNSUPPORTED_FACTS.intersection(item.reasons)
            or not any(f" {normalize(item.evidence)} " in text for text in transcripts)
        ):
            return False
    return any(
        normalize(sentence.text) == normalize(items[link].teks)
        for link in sentence.evidence_item_indexes
    )


def score(gold: list[GoldCase], measured: list[Observation]) -> dict[str, object]:
    observed = {case.id: case for case in measured}
    ids = {case.id for case in gold}
    if set(observed) != ids or len(observed) != len(measured) or len(ids) != len(gold):
        raise ValueError("ID referensi dan hasil harus unik dan sesuai")
    counts: Counter[str] = Counter()
    fields: dict[ClinicalField, Counter[str]] = defaultdict(Counter)
    fields_norm: dict[ClinicalField, Counter[str]] = defaultdict(Counter)
    codes: dict[CodeSystem, Counter[str]] = defaultdict(Counter)
    latencies: dict[str, list[float]] = defaultdict(list)
    peaks = []
    samples = []
    confidence_bins: dict[int, list[tuple[float, bool]]] = defaultdict(list)
    for expected in gold:
        found = observed[expected.id]
        reference = words(expected.transcript)
        hypothesis = words(found.transcript)
        reference_text, hypothesis_text = " ".join(reference), " ".join(hypothesis)
        counts.update(words=len(reference), chars=len(reference_text))
        counts["word_errors"] += edit_distance(reference, hypothesis)
        counts["char_errors"] += edit_distance(reference_text, hypothesis_text)
        reference_norm = words(normalize_spoken(expected.transcript))
        hypothesis_norm = words(normalize_spoken(found.transcript))
        counts.update(words_norm=len(reference_norm), chars_norm=len(" ".join(reference_norm)))
        counts["word_errors_norm"] += edit_distance(reference_norm, hypothesis_norm)
        counts["char_errors_norm"] += edit_distance(
            " ".join(reference_norm), " ".join(hypothesis_norm)
        )
        match = match_items(expected, found)
        relaxed: list[int] = []
        match_norm = match_items_normalized(expected, found, relaxed)
        counts["status_relaxed_norm"] += len(relaxed)
        for index, gold_item in enumerate(expected.items):
            fields[gold_item.field]["gold"] += 1
            fields[gold_item.field]["match"] += index in match
            fields_norm[gold_item.field]["gold"] += 1
            fields_norm[gold_item.field]["match"] += index in match_norm
        for predicted_item in found.result.items:
            if predicted_item.verdict != "ditolak":
                fields[predicted_item.field]["predicted"] += 1
            if predicted_item.verdict != "ditolak" and not UNSUPPORTED_FACTS.intersection(
                predicted_item.reasons
            ):
                fields_norm[predicted_item.field]["predicted"] += 1

        content_rows = [
            i for i, row in enumerate(found.result.soap) if row.text != "Tidak disebutkan"
        ]
        unsupported = [index for index in content_rows if not credible_soap(found, index)]
        counts.update(soap=len(content_rows), hallucinations=len(unsupported))
        if found.unsupported_soap_indexes is not None:
            manual = set(found.unsupported_soap_indexes)
            if manual - set(content_rows):
                raise ValueError(f"Anotasi SOAP di luar baris untuk {expected.id}")
            counts.update(manual_soap=len(content_rows), manual_hallucinations=len(manual))
        expected_misses = {normalize(entry) for entry in expected.omitted_mentions}
        detected = {normalize(entry.mention) for entry in found.result.missed}
        counts.update(
            missed_expected=len(expected_misses), missed_detected=len(expected_misses & detected)
        )

        predictions = {(code.item_index, code.system): code for code in found.result.codes}
        false_codes = []
        for entry in expected.codes:
            if entry.item_index >= len(expected.items):
                raise ValueError(f"Kode emas merujuk butir yang absen untuk {expected.id}")
            system = codes[entry.system]
            suggestion = predictions.get((match.get(entry.item_index, -1), entry.system))
            correct = suggestion is not None and suggestion.suggested_code == entry.code
            system["gold"] += 1
            system["top_1"] += correct
            system["top_5"] += bool(
                suggestion
                and any(candidate.code == entry.code for candidate in suggestion.candidates)
            )
            if not correct:
                false_codes.append(entry.item_index)
            if suggestion and suggestion.confidence is not None:
                bucket = min(9, int(suggestion.confidence * 10))
                confidence_bins[bucket].append((suggestion.confidence, correct))
        for stage, duration in found.latency_ms.items():
            if duration < 0:
                raise ValueError("Latensi tidak boleh negatif")
            latencies[stage].append(duration)
        if found.peak_vram_mib is not None:
            peaks.append(found.peak_vram_mib)
        failures = {
            "items": [i for i in range(len(expected.items)) if i not in match],
            "items_norm": [i for i in range(len(expected.items)) if i not in match_norm],
            "soap": unsupported,
            "codes": false_codes,
            "missed": sorted(expected_misses - detected),
        }
        if any(failures.values()):
            samples.append({"id": expected.id, **failures})

    matched = sum(field["match"] for field in fields.values())
    matched_norm = sum(field["match"] for field in fields_norm.values())
    predicted_norm = sum(field["predicted"] for field in fields_norm.values())
    total_gold = sum(field["gold"] for field in fields.values())
    total_predicted = sum(field["predicted"] for field in fields.values())
    gold_code_count = sum(system["gold"] for system in codes.values())
    total_confidence = sum(len(bucket) for bucket in confidence_bins.values())
    calibration = sum(
        abs(sum(confidence - float(correct) for confidence, correct in group))
        for group in confidence_bins.values()
    )
    return {
        "cases": len(gold),
        "wer": fraction(counts["word_errors"], counts["words"]),
        "cer": fraction(counts["char_errors"], counts["chars"]),
        "item_precision": fraction(matched, total_predicted),
        "item_recall": fraction(matched, total_gold),
        "omission_rate": fraction(total_gold - matched, total_gold),
        "wer_norm": fraction(counts["word_errors_norm"], counts["words_norm"]),
        "cer_norm": fraction(counts["char_errors_norm"], counts["chars_norm"]),
        "item_precision_norm": fraction(matched_norm, predicted_norm),
        "item_recall_norm": fraction(matched_norm, total_gold),
        "omission_rate_norm": fraction(total_gold - matched_norm, total_gold),
        "status_relaxed_norm": counts["status_relaxed_norm"],
        "items_predicted": total_predicted,
        "soap_unsupported_auto": fraction(counts["hallucinations"], counts["soap"]),
        "soap_unsupported_reviewed": fraction(
            counts["manual_hallucinations"], counts["manual_soap"]
        ),
        "missed_recall": fraction(counts["missed_detected"], counts["missed_expected"]),
        "codes_top_1": fraction(sum(system["top_1"] for system in codes.values()), gold_code_count),
        "codes_top_5": fraction(sum(system["top_5"] for system in codes.values()), gold_code_count),
        "confidence_ece": calibration / total_confidence if total_confidence else None,
        "confidence_count": total_confidence,
        "vram_peak_mib": max(peaks, default=None),
        "items_by_field": {
            name: {
                "precision": fraction(metric["match"], metric["predicted"]),
                "recall": fraction(metric["match"], metric["gold"]),
            }
            for name, metric in fields.items()
        },
        "fields_norm": {
            name: {
                "precision": fraction(metric["match"], metric["predicted"]),
                "recall": fraction(metric["match"], metric["gold"]),
            }
            for name, metric in fields_norm.items()
        },
        "codes_by_system": {
            name: {
                "top_1": fraction(metric["top_1"], metric["gold"]),
                "top_5": fraction(metric["top_5"], metric["gold"]),
                "count": metric["gold"],
            }
            for name, metric in codes.items()
        },
        "latency_ms": {
            stage: {
                "p50": values[ceil(0.50 * len(values)) - 1],
                "p95": values[ceil(0.95 * len(values)) - 1],
            }
            for stage, readings in latencies.items()
            if (values := sorted(readings))
        },
        "failures": samples,
    }


def require_reviewed(cases: list[GoldCase]) -> None:
    if len(cases) < 30 or len({case.specialty for case in cases}) < 3:
        raise ValueError("Diperlukan 30 role-play dari tiga spesialisasi")
    for case in cases:
        if not (
            180 <= case.duration_seconds <= 480
            and case.consent_id
            and case.doctor_review_id
            and case.coder_review_id
        ):
            raise ValueError(
                f"Metadata persetujuan, durasi atau tinjauan belum lengkap untuk {case.id}"
            )
        if any(code.code.upper().startswith("FAKE-") for code in case.codes):
            raise ValueError(f"Kode fixture pada dataset yang ditinjau untuk {case.id}")


def check_thresholds(metrics: dict[str, object], thresholds: dict[str, dict[str, float]]) -> None:
    if not thresholds:
        raise ValueError("Ambang untuk dataset ini belum ditetapkan")
    for name, bounds in thresholds.items():
        estimate = metrics.get(name)
        if not isinstance(estimate, (float, int)):
            raise ValueError(f"Metrik {name} belum terukur")
        for key, bound in bounds.items():
            if key not in {"min", "max"}:
                raise ValueError(f"Jenis ambang tidak dikenal untuk {name}")
            if (key == "min" and estimate < bound) or (key == "max" and estimate > bound):
                raise ValueError(f"{name}={estimate:.4f} melewati ambang {key}={bound:.4f}")


def fixture_observation() -> Observation:
    provider = FakeProvider()
    start = perf_counter()
    transcript = provider.transcribe()
    transcribe_ms = (perf_counter() - start) * 1000
    request = AnalyzeRequest(
        segments=[
            AnalyzeSegment.model_validate(segment.model_dump() | {"speaker": "tidak_diketahui"})
            for segment in transcript.segments
        ]
    )
    start = perf_counter()
    result = provider.analyze(request)
    analyze_ms = (perf_counter() - start) * 1000
    return Observation(
        id="FIKTIF-CPU-001",
        transcript=" ".join(segment.text for segment in transcript.segments),
        result=result,
        stt_models=[transcript.model],
        latency_ms={"transcribe": transcribe_ms, "analyze": analyze_ms},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Nilai keluaran MedVoice dengan referensi fiktif")
    parser.add_argument("--gold", required=True, type=Path)
    observed = parser.add_mutually_exclusive_group(required=True)
    observed.add_argument("--observed", type=Path)
    observed.add_argument("--cpu-fixture", action="store_true")
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--thresholds", type=Path)
    parser.add_argument("--reviewed", action="store_true")
    args = parser.parse_args()
    gold = load_gold(args.gold)
    observations = (
        [fixture_observation()]
        if args.cpu_fixture
        else TypeAdapter(list[Observation]).validate_json(args.observed.read_bytes())
    )
    if args.reviewed:
        require_reviewed(gold)
    metrics = score(gold, observations)
    report = {
        "label": "fiktif",
        "reviewed": args.reviewed,
        "models": sorted({row.result.model for row in observations}),
        "stt_models": sorted({model for row in observations for model in row.stt_models}),
        "prompt_versions": sorted({row.result.prompt_version for row in observations}),
        "metrics": metrics,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.with_suffix(".json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    markdown = [
        "# Evaluasi MedVoice",
        "",
        "Dataset fiktif dengan tinjauan dokter dan koder."
        if args.reviewed
        else "Dataset fiktif pengembangan.",
        "",
        "| Metrik | Nilai |",
        "| --- | --- |",
    ]
    markdown.extend(
        f"| `{key}` | {value if value is not None else 'Belum terukur'} |"
        for key, value in metrics.items()
        if not isinstance(value, (dict, list))
    )
    for title, key in (
        ("Butir menurut bidang", "items_by_field"),
        ("Kode menurut sistem", "codes_by_system"),
        ("Latensi per tahap (ms)", "latency_ms"),
    ):
        group = metrics[key]
        if isinstance(group, dict) and group:
            columns = list(next(iter(group.values())))
            markdown.extend(
                [
                    "",
                    f"## {title}",
                    "",
                    "| Kelompok | " + " | ".join(columns) + " |",
                    "| --- | " + " | ".join("---" for _ in columns) + " |",
                ]
            )
            for name, values in group.items():
                detail = " | ".join(
                    "Belum terukur" if row is None else str(row) for row in values.values()
                )
                markdown.append(f"| {name} | {detail} |")
    examples = metrics["failures"]
    if isinstance(examples, list) and examples:
        markdown.extend(["", "## Contoh kegagalan", ""])
        markdown.extend(
            f"- `{example['id']}` — {json.dumps(example, ensure_ascii=False)}"
            for example in examples[:5]
        )
    args.report.with_suffix(".md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    if args.thresholds:
        gates = json.loads(args.thresholds.read_text(encoding="utf-8"))
        check_thresholds(metrics, gates["reviewed" if args.reviewed else "fixture"])
    print(f"Evaluasi mencakup {len(gold)} kasus fiktif")


if __name__ == "__main__":
    main()
