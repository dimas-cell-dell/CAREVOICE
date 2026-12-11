import json
import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from time import monotonic
from typing import Any

from pydantic import Field, ValidationError

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeResult,
    AnalyzeSegment,
    ClinicalField,
    Contract,
    Item,
    Section,
    SOAPSentence,
    SummaryStatus,
)
from app.core.llm import LLMError
from app.core.numbers import normalize_spoken
from app.core.subjective import DEFAULT_ANCHOR, compose_subjective
from app.core.summary import summarize
from app.core.timing import AnalysisTimeout, Provider, generate_within
from app.core.validate import (
    DRUGS,
    UNCERTAIN,
    UNITS,
    UNSUPPORTED_FACTS,
    ClinicalStatement,
    ExtractedItem,
    facts,
    normalize,
    normalize_dose,
    numbers,
    omissions,
    validate,
)

PROMPTS = {
    name: (Path(__file__).resolve().parents[1] / "prompts" / f"extract_{name}.md").read_text(
        encoding="utf-8"
    )
    for name in ("v1", "v2")
}
PROMPT_VERSIONS = {name: sha256(text.encode()).hexdigest() for name, text in PROMPTS.items()}
PROMPT = PROMPTS["v1"]
PROMPT_VERSION = PROMPT_VERSIONS["v1"]
SECTION: dict[ClinicalField, Section] = {
    "keluhan_utama": "S",
    "keluhan_lain": "S",
    "riwayat": "S",
    "alergi": "S",
    "tanda_vital": "O",
    "pemeriksaan_fisik": "O",
    "penunjang": "O",
    "diagnosis": "A",
    "obat": "P",
    "tindakan": "P",
    "edukasi": "P",
    "rencana": "P",
}
SECTIONS: tuple[Section, ...] = ("S", "O", "A", "P")
# Jendela 20 segmen menurunkan recall validation 0,813 -> 0,771 (ADR 013); tetap 10.
MAX_WINDOW_SEGMENTS = 10


class QuoteSelection(ClinicalStatement):
    quote_id: str = Field(pattern=r"^q[0-9]+$")


class Extraction(Contract):
    items: list[QuoteSelection] = Field(max_length=60)


@dataclass(frozen=True)
class Quote:
    text: str
    segments: tuple[AnalyzeSegment, ...]


def windows(segments: list[AnalyzeSegment]) -> Iterable[list[AnalyzeSegment]]:
    window: list[AnalyzeSegment] = []
    characters = 0
    for segment in segments:
        fragments = segment.text.splitlines() or [segment.text]
        for fragment in fragments:
            for start in range(0, len(fragment), 1500):
                part = fragment[start : start + 1500]
                if not part.strip():
                    continue
                if window and (characters + len(part) > 3600 or len(window) == MAX_WINDOW_SEGMENTS):
                    yield window
                    window = [window[-1]] if len(window[-1].text) + len(part) <= 3600 else []
                    characters = sum(len(item.text) for item in window)
                window.append(segment.model_copy(update={"text": part}))
                characters += len(part)
    if window:
        yield window


def evidence_quotes(window: list[AnalyzeSegment]) -> dict[str, Quote]:
    quotes: list[Quote] = []
    previous: Quote | None = None
    for segment in window:
        text = segment.text.strip()
        sentences = re.split(r"(?<=[.!?])\s+", text)
        for sentence in sentences:
            if not sentence:
                continue
            if sentence.endswith("?"):
                question = (
                    f"{previous.text} {sentence}"
                    if previous and previous.segments == (segment,)
                    else sentence
                )
                previous = Quote(question if len(question) <= 1500 else sentence, (segment,))
                continue
            quotes.extend(Quote(clause, (segment,)) for clause in medication_clauses(sentence))
            if previous:
                combined = f"{previous.text} {sentence}"
                if len(combined) <= 1600:
                    sources = previous.segments
                    if sources[-1] != segment:
                        sources += (segment,)
                    quotes.append(Quote(combined, sources))
                previous = None
    return {f"q{index}": quote for index, quote in enumerate(quotes)}


def medication_clauses(sentence: str) -> list[str]:
    # Bila sumber memuat daftar terapi lanjutan, pisahkan hanya nama dengan dosis eksplisit.
    names = list(DRUGS.finditer(sentence))
    if (
        len(names) < 2
        or names[0].start() != 0
        or not re.search(r"\b(?:diteruskan|dilanjutkan)\.?$", sentence, re.I)
        or re.search(
            r"\b(?:tidak|belum|jangan|bukan|tanpa|kecuali|bila|jika|atau)\b", sentence, re.I
        )
    ):
        return [sentence]
    clauses = []
    for current, following in pairwise(names):
        between = sentence[current.end() : following.start()]
        separator = re.search(r"(?:,?\s+dan|,)\s*$", between, re.I)
        if not separator or not UNITS.search(between[: separator.start()]):
            return [sentence]
        clauses.append(sentence[current.start() : current.end() + separator.start()].strip())
    last = sentence[names[-1].start() :]
    if not UNITS.search(last):
        return [sentence]
    return [*clauses, last]


def extraction_schema(quotes: dict[str, Quote]) -> dict[str, Any]:
    schema = Extraction.model_json_schema()
    properties = schema["$defs"]["QuoteSelection"]["properties"]
    quote_id = properties.pop("quote_id")
    quote_id["enum"] = list(quotes)
    schema["$defs"]["QuoteSelection"]["properties"] = {"quote_id": quote_id, **properties}
    return schema


def compose_soap(items: list[Item], anchor: str = DEFAULT_ANCHOR) -> list[SOAPSentence]:
    rows: dict[Section, list[SOAPSentence]] = {section: [] for section in SECTIONS}
    # S disusun per periode waktu (Revisi C); O, A, P tetap satu kalimat per butir.
    rows["S"] = compose_subjective(items, anchor)
    for index, item in enumerate(items):
        if item.verdict == "ditolak" or set(item.reasons) & UNSUPPORTED_FACTS or not item.teks:
            continue
        section = SECTION[item.field]
        if section == "S" or (item.field == "obat" and item.status == "dilaporkan_pasien"):
            # Sudah masuk komposer S (obat laporan pasien = riwayat pengobatan).
            continue
        if item.status == "direncanakan" and section == "O":
            section = "P"
        suspicion = item.field == "diagnosis" and (
            item.status == "dilaporkan_pasien" or bool(UNCERTAIN.search(item.evidence))
        )
        text = item.teks if item.teks.endswith((".", "!", "?")) else f"{item.teks}."
        rows[section].append(
            SOAPSentence(
                section=section,
                idx=len(rows[section]),
                text=text,
                evidence_item_indexes=[index],
                is_ai_suspicion=suspicion,
                flagged=item.verdict == "ditandai",
            ),
        )
    return [
        sentence
        for section in SECTIONS
        for sentence in (
            rows[section]
            or [
                SOAPSentence(
                    section=section,
                    idx=0,
                    text="Tidak disebutkan",
                    evidence_item_indexes=[],
                )
            ]
        )
    ]


def manual(
    model: str,
    attempts: int,
    version: str = PROMPT_VERSION,
    summary_status: SummaryStatus = "nonaktif",
) -> AnalyzeResult:
    return AnalyzeResult(
        model=model,
        prompt_version=version,
        attempts=attempts,
        manual=True,
        dropped=0,
        low_quality=True,
        items=[],
        missed=[],
        codes=[],
        codes_error="",
        soap=[],
        summary="",
        summary_status=summary_status,
    )


def mark_conflicts(items: list[Item]) -> None:
    groups: dict[tuple[str, frozenset[str]], list[Item]] = {}
    for item in items:
        concepts = frozenset(facts(item.teks))
        if concepts and item.verdict != "ditolak" and item.status != "direncanakan":
            groups.setdefault((item.field, concepts), []).append(item)
    for group in groups.values():
        if len({item.status == "dinegasi" for item in group}) == 2:
            for item in group:
                item.verdict = "ditandai"
                item.reasons.append("pernyataan_bertentangan")


def signature(item: Item) -> frozenset[str]:
    return frozenset(facts(normalize_dose(item.teks)) | numbers(f"{item.teks} {item.dosis}"))


def same_fact(left: Item, right: Item) -> bool:
    # Jendela yang bertumpang tindih dapat mengekstrak fakta yang sama dengan susunan kata
    # berbeda. Fakta dianggap sama bila bidang, status, konsep, dan angka sama serta
    # buktinya berbagi segmen.
    return (
        left.field == right.field
        and left.status == right.status
        and bool(set(left.segment_idxs) & set(right.segment_idxs))
        and (normalize(left.teks) == normalize(right.teks) or signature(left) == signature(right))
    )


def cite(selection: QuoteSelection, quote: Quote) -> ExtractedItem:
    return ExtractedItem(
        **selection.model_dump(exclude={"quote_id"}),
        evidence=quote.text,
        segment_idxs=[segment.idx for segment in quote.segments],
    )


def unsupported(item: Item) -> int:
    return len(UNSUPPORTED_FACTS.intersection(item.reasons)) + (item.verdict == "ditolak") * 10


def reanchor(
    selection: QuoteSelection, quotes: dict[str, Quote], segments: dict[int, AnalyzeSegment]
) -> ExtractedItem:
    # Model kadang menunjuk kalimat di sebelah fakta. Bila kutipan pilihan tidak mendukung
    # butir, pilih kutipan lain di jendela yang sama dengan dukungan lebih baik.
    # Bukti tetap verbatim; butir yang tidak didukung kutipan mana pun tetap ditandai.
    chosen = cite(selection, quotes[selection.quote_id])
    baseline = unsupported(validate(chosen, segments))
    if not baseline:
        return chosen
    order = list(quotes)
    origin = order.index(selection.quote_id)
    best: tuple[int, int, int, ExtractedItem] | None = None
    for position, quote_id in enumerate(order):
        if quote_id == selection.quote_id:
            continue
        candidate = cite(selection, quotes[quote_id])
        checked = validate(candidate, segments)
        rank = (unsupported(checked), len(checked.reasons), abs(position - origin), candidate)
        if rank[0] < baseline and (best is None or rank[:3] < best[:3]):
            best = rank
    return chosen if best is None else best[3]


class WindowFailed(Exception):
    pass


def analyze(
    request: AnalyzeRequest,
    provider: Provider,
    model_name: str,
    *,
    budget_seconds: float = 780,
    prompt_name: str = "v1",
    parallel: int = 1,
    with_summary: bool = False,
) -> AnalyzeResult:
    prompt, version = PROMPTS[prompt_name], PROMPT_VERSIONS[prompt_name]
    # Idempoten: transkrip yang sudah dinormalisasi oleh /transcribe tidak berubah.
    request = AnalyzeRequest(
        segments=[
            segment.model_copy(update={"text": normalize_spoken(segment.text)})
            for segment in request.segments
        ],
        admission_label=request.admission_label,
    )
    segments = {segment.idx: segment for segment in request.segments}
    attempts = 0
    candidates: list[ExtractedItem] = []
    model = model_name
    started = monotonic()

    tried: list[int] = []  # percobaan per panggilan, aman dipakai lintas utas

    def extract(window: list[AnalyzeSegment]) -> tuple[list[ExtractedItem], int]:
        quotes = evidence_quotes(window)
        if not quotes:
            return [], 0
        schema = extraction_schema(quotes)
        data = json.dumps(
            [
                {
                    "quote_id": quote_id,
                    "speaker": [segment.speaker for segment in quote.segments],
                    "text": quote.text,
                }
                for quote_id, quote in quotes.items()
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        feedback = ""
        for attempt in range(1, 4):
            remaining = budget_seconds - (monotonic() - started)
            if remaining <= 0:
                raise AnalysisTimeout
            tried.append(attempt)
            try:
                response = generate_within(provider, prompt + feedback, data, schema, remaining)
                batch = Extraction.model_validate_json(response)
            except ValidationError:
                feedback = "\nRespons sebelumnya gagal validasi. Kembalikan objek sesuai skema."
                continue
            if any(item.quote_id not in quotes for item in batch.items):
                feedback = "\nSalah satu quote_id tidak tersedia. Pakai quote_id dari masukan."
                continue
            return [reanchor(item, quotes, segments) for item in batch.items], attempt
        raise WindowFailed

    try:
        model = provider.identify()
        parts = list(windows(request.segments))
        if parallel > 1 and len(parts) > 1:
            # Ollama men-decode beberapa jendela dalam satu batch GPU (OLLAMA_NUM_PARALLEL).
            with ThreadPoolExecutor(max_workers=min(parallel, len(parts))) as pool:
                outcomes = list(pool.map(extract, parts))
        else:
            outcomes = [extract(window) for window in parts]
        for found, used in outcomes:
            candidates.extend(found)
            attempts = max(attempts, used)
        summary = ""
        summary_status: SummaryStatus = "nonaktif"
        if with_summary:
            # Setelah ekstraksi dan sebelum model dilepas; kegagalan hanya mengosongkan ringkasan.
            summary, summary_status = summarize(
                request.segments, provider, lambda: budget_seconds - (monotonic() - started)
            )
    except (WindowFailed, LLMError, AnalysisTimeout):
        return manual(
            model,
            max([attempts, *tried]),
            version,
            "gagal" if with_summary else "nonaktif",
        )
    finally:
        try:
            provider.unload()
        except LLMError:
            pass

    items: list[Item] = []
    rank = {"ditolak": 0, "ditandai": 1, "diterima": 2}
    for candidate in candidates:
        item = validate(candidate, segments)
        duplicate = next((index for index, kept in enumerate(items) if same_fact(kept, item)), None)
        if duplicate is None:
            items.append(item)
        elif rank[item.verdict] > rank[items[duplicate].verdict]:
            items[duplicate] = item
    mark_conflicts(items)
    dropped = sum(item.verdict == "ditolak" for item in items)
    transcript_words = sum(len(normalize(segment.text).split()) for segment in request.segments)
    return AnalyzeResult(
        model=model,
        prompt_version=version,
        attempts=attempts,
        manual=False,
        dropped=dropped,
        low_quality=transcript_words < 12 or len(items) < 2 or dropped > len(items) / 3,
        items=items,
        missed=omissions(items, request.segments),
        codes=[],
        codes_error="terminology_not_loaded",
        soap=compose_soap(items, request.admission_label),
        summary=summary,
        summary_status=summary_status,
    )
