from functools import partial
from pathlib import Path
from random import Random
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.schemas import Candidate, CodeSystem, Item
from app.config import Settings
from app.core.codes import CodeMappingTimeout, fixture_ranker, map_codes, select_with_ollama
from app.core.llm import LLMError, OllamaClient
from app.core.terminology import FIXTURE_EMBEDDING, FixtureEmbedder, Terminology
from app.main import create_app
from terminology.importers.build import ROOT, build, read_entries


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> Terminology:
    target = tmp_path_factory.mktemp("terminology") / "fixture.sqlite"
    entries = read_entries([ROOT / "fixtures" / "codes_fiktif.csv"], fixture=True)
    embedder = FixtureEmbedder()
    build(target, entries, FIXTURE_EMBEDDING, embedder)
    return Terminology(target, embedder)


@pytest.fixture
def item() -> Item:
    return Item(
        field="diagnosis",
        status="dinyatakan_dokter",
        teks="Hipertensi tidak terkontrol",
        evidence="Diagnosis hipertensi tidak terkontrol",
        segment_idxs=[0],
        start_ms=0,
        end_ms=1000,
        verdict="diterima",
    )


def test_index_api_verifies_full_code_and_limits(index: Terminology, tmp_path: Path) -> None:
    key = "fiktif-terminologi-test-123"
    settings = Settings(
        ai_provider="local",
        ai_service_key=SecretStr(key),
        stt_model_path=tmp_path,
        terminology_database=index.path,
    )
    with TestClient(create_app(settings), headers={"X-AI-Service-Key": key}) as client:
        prefix = "/ai/v1/terminology"
        response = client.get(f"{prefix}/KFA/search", params={"q": "metfornin", "limit": 1})
        assert response.status_code == 200
        assert response.json() == [{"code": "FAKE-KFA-002", "display": "CONTOH FIKTIF — Metformin"}]
        assert client.get(f"{prefix}/KFA/codes/FAKE-KFA-002").json() == response.json()[0]
        assert client.get(f"{prefix}/KFA/codes/FAKE-ICD10-001").status_code == 404
        assert (
            client.get(f"{prefix}/KFA/search", params={"q": "boron", "limit": 26}).status_code
            == 422
        )
        assert {row["code"] for row in client.get("/ai/v1/health").json()["terminology"]} == {
            "ICD10",
            "ICD9CM",
            "KFA",
            "LOINC",
        }


def test_1000_randomized_ranker_requests_cannot_emit_out_of_table_codes(
    index: Terminology,
    item: Item,
) -> None:
    def foreign_ranker(code: str, _query: str, _choices: list[Candidate]) -> str:
        return code

    rng = Random(20261118)
    cases: list[tuple[CodeSystem, dict[str, str]]] = [
        ("ICD10", {"field": "diagnosis", "teks": "hipertensi"}),
        ("ICD9CM", {"field": "tindakan", "teks": "fisioterapi"}),
        ("LOINC", {"field": "penunjang", "teks": "HbA1c"}),
        ("KFA", {"field": "obat", "teks": "metformin", "nama": "metformin"}),
    ]
    for _ in range(1000):
        system, updates = rng.choice(cases)
        allowed = rng.getrandbits(1) == 1
        foreign_code = f"FAKE-OUTSIDE-{rng.getrandbits(40):010X}"
        (suggestion,) = map_codes(
            index,
            [item.model_copy(update=updates)],
            fixture_ranker if allowed else partial(foreign_ranker, foreign_code),
        )
        assert suggestion.system == system and suggestion.system_version == "fixture-2026-11-18"
        assert suggestion.final_code == ""
        assert all(
            index.lookup(system, candidate.code) is not None for candidate in suggestion.candidates
        )
        if allowed:
            assert index.lookup(system, suggestion.suggested_code) is not None
            assert suggestion.confidence is None and suggestion.state == "saran"
        else:
            assert not suggestion.suggested_code and suggestion.state == "kosong"
            assert suggestion.reason == "kode_tidak_ada_di_tabel"


def test_review_states_are_preserved(index: Terminology, item: Item) -> None:
    changes = [
        {"status": "dinegasi"},
        {"status": "direncanakan"},
        {"status": "dilaporkan_pasien"},
        {"evidence": "kemungkinan hipertensi"},
        {"verdict": "ditandai"},
    ]
    results = map_codes(index, [item.model_copy(update=patch) for patch in changes], fixture_ranker)
    assert [result.reason for result in results] == [
        "dinegasi_tidak_dikodekan",
        "direncanakan_tidak_dikodekan",
        "bukan_diagnosis_dokter",
        "dugaan_tidak_dikodekan",
        "butir_ditandai",
    ]
    assert all(not result.candidates and not result.suggested_code for result in results)
    with pytest.raises(CodeMappingTimeout):
        map_codes(index, [item], fixture_ranker, max_seconds=0)


def test_ollama_term_selection_and_embedding_protocol() -> None:
    class FakeOllama(OllamaClient):
        def request(
            self, path: str, payload: dict[str, Any] | None, timeout: float
        ) -> dict[str, Any]:
            assert payload is not None
            if path == "/api/embed":
                return (
                    {"embeddings": [[1, 0]]}
                    if payload["input"] == ["fiktif"]
                    else {"embeddings": [[]]}
                )
            assert path == "/api/chat" and timeout == 20
            assert payload["format"]["properties"]["code"]["enum"] == ["", "FAKE-KFA-001"]
            return {"message": {"content": '{"code":"FAKE-KFA-001"}'}}

    client = FakeOllama("http://127.0.0.1:11434", "fixture-fiktif")
    assert client.embed(["fiktif"]) == [[1.0, 0.0]]
    with pytest.raises(LLMError, match="ollama_invalid_embeddings"):
        client.embed(["invalid"])
    allowed = [Candidate(code="FAKE-KFA-001", display="Contoh obat fiktif", sim=0.9)]
    assert select_with_ollama(client, "obat", allowed) == "FAKE-KFA-001"
