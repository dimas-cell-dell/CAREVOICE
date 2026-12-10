import json
from collections.abc import Callable
from pathlib import Path
from time import monotonic

from pydantic import Field

from app.api.schemas import (
    Candidate,
    ClinicalField,
    CodeReason,
    CodeSuggestion,
    CodeSystem,
    Contract,
    Item,
)
from app.core.llm import OllamaClient
from app.core.terminology import Terminology
from app.core.validate import UNCERTAIN

SYSTEM: dict[ClinicalField, CodeSystem] = {
    "diagnosis": "ICD10",
    "tindakan": "ICD9CM",
    "obat": "KFA",
    "penunjang": "LOINC",
}
RERANK_PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "rerank_v1.md").read_text(
    encoding="utf-8"
)
Ranker = Callable[[str, list[Candidate]], str]


class Choice(Contract):
    code: str = Field(max_length=80)


def fixture_ranker(_query: str, candidates: list[Candidate]) -> str:
    return candidates[0].code


def select_with_ollama(client: OllamaClient, query: str, candidates: list[Candidate]) -> str:
    schema = Choice.model_json_schema()
    schema["properties"]["code"]["enum"] = ["", *(candidate.code for candidate in candidates)]
    payload = {
        "query": query,
        "candidates": [candidate.model_dump(exclude={"sim"}) for candidate in candidates],
    }
    raw = client.generate(
        RERANK_PROMPT, json.dumps(payload, ensure_ascii=False), schema, timeout=20
    )
    return Choice.model_validate_json(raw).code


def ineligible(item: Item) -> CodeReason:
    if item.status == "dinegasi":
        return "dinegasi_tidak_dikodekan"
    if UNCERTAIN.search(item.evidence):
        return "dugaan_tidak_dikodekan"
    if item.status == "direncanakan":
        return "direncanakan_tidak_dikodekan"
    if item.field == "diagnosis" and item.status != "dinyatakan_dokter":
        return "bukan_diagnosis_dokter"
    return "butir_ditandai" if item.verdict == "ditandai" else ""


class CodeMappingTimeout(Exception):
    pass


def map_codes(
    index: Terminology, items: list[Item], rank: Ranker, *, max_seconds: float = 70
) -> list[CodeSuggestion]:
    stop = monotonic() + max_seconds
    versions = {table.code: table.version for table in index.status()}
    suggestions = []
    for item_index, item in enumerate(items):
        if monotonic() >= stop:
            raise CodeMappingTimeout
        system = SYSTEM.get(item.field)
        if system is None or item.verdict == "ditolak" or system not in versions:
            continue
        reason = ineligible(item)
        suggestion = CodeSuggestion(
            item_index=item_index,
            system=system,
            system_version=versions[system],
            candidates=[],
            suggested_code="",
            suggested_display="",
            state="kosong",
            reason=reason,
        )
        suggestions.append(suggestion)
        if reason:
            continue
        query = (item.nama if system == "KFA" else item.teks).strip()
        suggestion.candidates = index.search(system, query, 5)
        if not suggestion.candidates:
            suggestion.reason = "tidak_ada_kandidat"
            continue
        selected = rank(query, suggestion.candidates)
        if not selected:
            suggestion.reason = "llm_tidak_ada_yang_cocok"
            continue
        allowed = {candidate.code for candidate in suggestion.candidates}
        if selected not in allowed or (entry := index.lookup(system, selected)) is None:
            suggestion.reason = "kode_tidak_ada_di_tabel"
            continue
        suggestion.suggested_code = entry.code
        suggestion.suggested_display = entry.display
        suggestion.state = "saran"
        suggestion.reason = "keyakinan_rendah"
    return suggestions
