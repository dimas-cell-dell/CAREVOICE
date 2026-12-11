"""Ringkasan transkrip untuk bantu baca dokter (Revisi B).

Ringkasan bukan bagian SOAP dan tidak dikirim ke SIMRS. Pagar bukti: setiap angka, satuan, nama
obat, dan istilah klinis di ringkasan harus ada di transkrip. Ringkasan yang gagal pagar setelah
percobaan ulang tidak dikembalikan (status `gagal`), tidak pernah dipalsukan.
"""

import json
import re
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Annotated

from pydantic import Field, ValidationError

from app.api.schemas import AnalyzeSegment, Contract, SummaryStatus
from app.core import lexicon
from app.core.llm import LLMError
from app.core.timing import AnalysisTimeout, Provider, generate_within
from app.core.validate import DRUGS, UNITS, mention_key, normalize, numbers

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "summary_v1.md").read_text(
    encoding="utf-8"
)
SUMMARY_VERSION = sha256(PROMPT.encode()).hexdigest()
# num_ctx Ollama 4096 token: prompt ±350 token, keluaran ±400 token, sisanya transkrip.
CHUNK_CHARACTERS = 5000
MIN_WORDS = 12
MAX_ATTEMPTS = 3
# Istilah klinis kamus dan padanan medis istilah awam: ringkasan tidak boleh memunculkan istilah
# medis yang tidak diucapkan (mis. "hipertensi" padahal pasien bilang "darah tinggi").
TERMS = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(term)
        for term in sorted(
            {*lexicon.CLINICAL_TERMS, *lexicon.LAY_TO_MEDICAL.values()}, key=len, reverse=True
        )
    )
    + r")\b",
    re.I,
)

Sentence = Annotated[str, Field(min_length=2, max_length=500)]


class SummaryDraft(Contract):
    kalimat: list[Sentence] = Field(min_length=1, max_length=6)


class SummaryRejected(Exception):
    pass


def drug_names(text: str) -> set[str]:
    found = set()
    for match in DRUGS.finditer(text):
        name = match[0].casefold()
        found.add(lexicon.DRUG_VARIANTS.get(name) or lexicon.BRAND_TO_GENERIC.get(name) or name)
    return found


def unsupported(summary: str, source: str) -> list[str]:
    """Sebutan di ringkasan yang tidak didukung sumber, untuk umpan balik ke LLM lokal saja."""
    problems: list[str] = []
    problems += sorted(numbers(summary) - numbers(source))
    source_units = {mention_key(match[0]) for match in UNITS.finditer(source)}
    problems += sorted(
        {match[0] for match in UNITS.finditer(summary) if mention_key(match[0]) not in source_units}
    )
    problems += sorted(drug_names(summary) - drug_names(source))
    spoken = {match[0].casefold() for match in TERMS.finditer(source)}
    problems += sorted({match[0].casefold() for match in TERMS.finditer(summary)} - spoken)
    return list(dict.fromkeys(problems))


def chunks(
    segments: list[AnalyzeSegment], limit: int = CHUNK_CHARACTERS
) -> list[list[dict[str, str]]]:
    parts: list[list[dict[str, str]]] = []
    current: list[dict[str, str]] = []
    size = 0
    for segment in segments:
        for start in range(0, len(segment.text), limit):
            text = segment.text[start : start + limit].strip()
            if not text:
                continue
            if current and size + len(text) > limit:
                parts.append(current)
                current, size = [], 0
            current.append({"speaker": segment.speaker, "text": text})
            size += len(text)
    if current:
        parts.append(current)
    return parts


def compose(draft: SummaryDraft) -> str:
    sentences = [" ".join(sentence.split()) for sentence in draft.kalimat]
    return " ".join(
        sentence if sentence.endswith((".", "!", "?")) else f"{sentence}." for sentence in sentences
    ).strip()


def draft(provider: Provider, data: str, source: str, remaining: Callable[[], float]) -> str:
    schema = SummaryDraft.model_json_schema()
    feedback = ""
    for _ in range(MAX_ATTEMPTS):
        seconds = remaining()
        if seconds <= 0:
            raise AnalysisTimeout
        try:
            text = compose(
                SummaryDraft.model_validate_json(
                    generate_within(provider, PROMPT + feedback, data, schema, seconds)
                )
            )
        except ValidationError:
            feedback = "\nRespons sebelumnya gagal validasi. Kembalikan objek sesuai skema."
            continue
        problems = unsupported(text, source)
        if not problems:
            return text
        feedback = (
            "\nRingkasan sebelumnya memuat sebutan yang tidak ada di transkrip: "
            + ", ".join(problems)
            + ". Hapus sebutan itu atau pakai kata persis dari transkrip."
        )
    raise SummaryRejected


def summarize(
    segments: list[AnalyzeSegment], provider: Provider, remaining: Callable[[], float]
) -> tuple[str, SummaryStatus]:
    if sum(len(normalize(segment.text).split()) for segment in segments) < MIN_WORDS:
        return "", "kosong"
    source = " ".join(segment.text for segment in segments)
    try:
        parts = chunks(segments)
        if len(parts) == 1:
            return draft(
                provider, json.dumps(parts[0], ensure_ascii=False), source, remaining
            ), "ok"
        # Map-reduce: ringkas tiap bagian, lalu gabungkan. Pagar bukti selalu memakai transkrip.
        partials = [
            draft(
                provider,
                json.dumps(part, ensure_ascii=False),
                " ".join(row["text"] for row in part),
                remaining,
            )
            for part in parts
        ]
        data = json.dumps({"bagian": partials}, ensure_ascii=False)
        return draft(provider, data, source, remaining), "ok"
    except (SummaryRejected, LLMError, AnalysisTimeout):
        return "", "gagal"
