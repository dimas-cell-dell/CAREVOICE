import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st

from app.api.schemas import (
    AnalyzeRequest,
    AnalyzeSegment,
    ClinicalField,
    ItemStatus,
    Section,
    Speaker,
)
from app.core.analyze import (
    analyze,
    compose_soap,
    evidence_quotes,
    extraction_schema,
    mark_conflicts,
    windows,
)
from app.core.llm import LLMError, OllamaClient
from app.core.validate import ExtractedItem, matched_quote, omissions, unusual_vital, validate


def segment(idx: int, text: str, speaker: Speaker = "dokter") -> AnalyzeSegment:
    return AnalyzeSegment(
        idx=idx, start_ms=idx * 1000, end_ms=(idx + 1) * 1000, speaker=speaker, text=text
    )


@pytest.mark.parametrize(
    ("speaker", "quote", "field", "status", "statement", "section"),
    [
        (
            "dokter",
            "Amlodipin 10 miligram satu kali sehari pagi.",
            "obat",
            "direncanakan",
            "Amlodipin 10 mg satu kali sehari pagi",
            "P",
        ),
        ("pasien", "Saya demam dan tidak muntah.", "keluhan_lain", "dinegasi", "Tidak muntah", "S"),
        ("dokter", "Rujuk fisioterapi.", "tindakan", "direncanakan", "Rujuk fisioterapi", "P"),
        (
            "dokter",
            "Diagnosis hipertensi tidak terkontrol.",
            "diagnosis",
            "dinyatakan_dokter",
            "Hipertensi tidak terkontrol",
            "A",
        ),
        (
            "dokter",
            "Tensinya 158 per 96.",
            "tanda_vital",
            "dinyatakan_dokter",
            "TD 158/96 mmHg",
            "O",
        ),
    ],
)
def test_five_gold_fragments(
    speaker: Speaker,
    quote: str,
    field: ClinicalField,
    status: ItemStatus,
    statement: str,
    section: Section,
) -> None:
    original = segment(0, quote, speaker)
    candidate = ExtractedItem(
        field=field,
        status=status,
        teks=statement,
        nama="Amlodipin" if field == "obat" else "",
        dosis="10 miligram satu kali sehari" if field == "obat" else "",
        evidence=quote,
        segment_idxs=[0],
    )
    item = validate(candidate, {0: original})
    assert item.verdict == "diterima"
    assert (item.field, item.status, item.segment_idxs) == (field, status, [0])
    assert item.evidence and item.evidence in original.text
    if field == "obat":
        assert item.dosis == "10 mg 1x/hari"
    evidenced = [row for row in compose_soap([item]) if row.evidence_item_indexes]
    assert [(line.section, line.evidence_item_indexes) for line in evidenced] == [(section, [0])]


@given(st.text(alphabet="qzx496", min_size=1, max_size=80))
@hypothesis_settings(max_examples=50, deadline=None)
def test_quotes_with_no_overlap_are_rejected(evidence: str) -> None:
    source = segment(0, "Pasien menyebut batuk dan hidung tersumbat.")
    item = validate(
        ExtractedItem(
            field="keluhan_lain",
            status="dilaporkan_pasien",
            teks="Batuk",
            nama="",
            dosis="",
            evidence=evidence,
            segment_idxs=[0],
        ),
        {0: source},
    )
    assert item.verdict == "ditolak"
    assert item.reasons == ["bukti_tidak_ditemukan"]
    assert all(line.text == "Tidak disebutkan" for line in compose_soap([item]))


def test_fuzzy_quote_returns_source_spelling() -> None:
    assert (
        matched_quote("Dokter menyebut hipertensi esensial.", "hipertnsi esensial")
        == "hipertensi esensial"
    )


def test_wrong_speaker_and_unfounded_numbers() -> None:
    source = segment(0, "Saya pernah diberi tahu ada diabetes.", "pasien")
    candidate = ExtractedItem(
        field="diagnosis",
        status="dinyatakan_dokter",
        teks="Diabetes",
        nama="",
        dosis="",
        evidence="ada diabetes",
        segment_idxs=[0],
    )
    result = validate(candidate, {0: source})
    assert result.status == "dilaporkan_pasien"
    assert result.reasons == ["pembicara_tidak_sesuai"]
    assert any(row.is_ai_suspicion for row in compose_soap([result]))
    false = validate(candidate.model_copy(update={"teks": "Diabetes tipe 2"}), {0: source})
    assert "angka_tidak_didukung" in false.reasons
    assert all(row.text == "Tidak disebutkan" for row in compose_soap([false]))


def test_pressure_cannot_combine_numbers_from_separate_readings() -> None:
    source = segment(0, "Tensinya 158 per 96. Sebelumnya tensinya 130/80.")
    candidate = ExtractedItem(
        field="tanda_vital",
        status="dinyatakan_dokter",
        teks="TD 158 / 80 mmHg",
        evidence=source.text,
        segment_idxs=[0],
    )
    result = validate(candidate, {0: source})
    assert result.reasons == ["angka_tidak_didukung"]
    assert all(not line.evidence_item_indexes for line in compose_soap([result]))
    assert {missed.mention for missed in omissions([result], [source])} == {"158 per 96", "130/80"}


def test_quote_keeps_percentage_unit_for_omission_check() -> None:
    source = segment(0, "Hasil HbA1c 8,2%.")
    candidate = ExtractedItem(
        field="penunjang",
        status="dinyatakan_dokter",
        teks="HbA1c 8,2 persen",
        evidence="HbA1c 8,2%",
        segment_idxs=[0],
    )
    result = validate(candidate, {0: source})
    assert result.evidence == "HbA1c 8,2%"
    assert result.verdict == "diterima"
    assert omissions([result], [source]) == []
    without_unit = validate(candidate, {0: segment(0, "Hasil HbA1c 8,2.")})
    assert without_unit.reasons == ["teks_tidak_didukung"]


def test_question_does_not_become_a_soap_fact() -> None:
    source = segment(0, "Ada nyeri dada?")
    candidate = ExtractedItem(
        field="keluhan_lain",
        status="dinyatakan_dokter",
        teks="Nyeri dada",
        nama="",
        dosis="",
        evidence="Ada nyeri dada",
        segment_idxs=[0],
    )
    result = validate(candidate, {0: source})
    assert result.evidence == "Ada nyeri dada?"
    assert result.reasons == ["bukti_hanya_pertanyaan"]
    assert all(row.text == "Tidak disebutkan" for row in compose_soap([result]))


def test_planned_exam_goes_to_plan() -> None:
    source = segment(0, "Kita cek darah lengkap dulu.")
    candidate = ExtractedItem(
        field="penunjang",
        status="dinyatakan_dokter",
        teks="Darah lengkap",
        nama="",
        dosis="",
        evidence="Kita cek darah lengkap",
        segment_idxs=[0],
    )
    result = validate(candidate, {0: source})
    assert result.status == "direncanakan"
    assert [row.section for row in compose_soap([result]) if row.evidence_item_indexes] == ["P"]
    mislabeled = validate(candidate.model_copy(update={"status": "dinegasi"}), {0: source})
    assert mislabeled.status == "direncanakan"
    assert mislabeled.reasons == ["status_negasi_dikoreksi"]
    assert [row.section for row in compose_soap([mislabeled]) if row.evidence_item_indexes] == ["P"]
    asserted = validate(
        candidate.model_copy(update={"teks": "Tidak cek darah lengkap"}), {0: source}
    )
    assert asserted.reasons == ["negasi_tidak_didukung"]
    assert all(not row.evidence_item_indexes for row in compose_soap([asserted]))


def test_contradictions_and_units_are_flagged() -> None:
    first = segment(0, "Saya mengalami sesak.", "pasien")
    second = segment(1, "Saya tidak sesak.", "pasien")
    source = {0: first, 1: second}
    item = ExtractedItem(
        field="keluhan_lain",
        status="dilaporkan_pasien",
        teks="Sesak",
        nama="",
        dosis="",
        evidence="mengalami sesak",
        segment_idxs=[0],
    )
    negated = item.model_copy(
        update={"teks": "Tidak sesak", "evidence": "tidak sesak", "segment_idxs": [1]}
    )
    items = [validate(item, source), validate(negated, source)]
    mark_conflicts(items)
    assert all("pernyataan_bertentangan" in butir.reasons for butir in items)
    assert sum(line.flagged for line in compose_soap(items)) == 2

    drug = segment(0, "Metformin 500 mg.")
    medication = ExtractedItem(
        field="obat",
        status="dinyatakan_dokter",
        teks="Metformin 500 mg",
        nama="Metformin",
        dosis="500 ml",
        evidence="Metformin 500 mg",
        segment_idxs=[0],
    )
    mismatched = validate(medication, {0: drug})
    assert "dosis_tidak_didukung" in mismatched.reasons
    assert all(not line.evidence_item_indexes for line in compose_soap([mismatched]))


def test_omissions_capture_only_missed_entities() -> None:
    source = segment(0, "Metformin 500 mg dan parasetamol. Tensinya 158 per 96. HbA1c 8,2 persen.")
    candidate = ExtractedItem(
        field="obat",
        status="dinyatakan_dokter",
        teks="Metformin 500 mg",
        nama="metformin",
        dosis="500 mg",
        evidence="Metformin 500 mg dan parasetamol",
        segment_idxs=[0],
    )
    entries = omissions([validate(candidate, {0: source})], [source])
    assert {(row.kind, row.mention) for row in entries} == {
        ("obat", "parasetamol"),
        ("angka_satuan", "158 per 96"),
        ("istilah_vocab", "HbA1c"),
        ("angka_satuan", "8,2 persen"),
    }
    assert unusual_vital("Tensi 60/170") and unusual_vital("Suhu 95")
    assert unusual_vital("Nadi 500") and not unusual_vital("Nadi 84")


class MockOllama(OllamaClient):
    def __init__(self, values: list[str], fail: bool = False) -> None:
        super().__init__("http://127.0.0.1:11434", "uji-fiktif")
        self.values = values
        self.fail = fail
        self.prompts: list[str] = []
        self.released = False

    def request(self, path: str, payload: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
        if path == "/api/tags":
            return {"models": [{"name": self.model, "digest": "a" * 64}]}
        if path == "/api/generate":
            self.released = True
            return {}
        if self.fail:
            raise LLMError("fixture_unavailable")
        assert payload is not None and payload["format"]["properties"]["items"]
        self.prompts.append(payload["messages"][0]["content"])
        return {"message": {"content": self.values.pop(0)}}


def test_json_retry_and_deduplication() -> None:
    source = segment(0, "Pasien demam.", "pasien")
    item = {
        "quote_id": "q0",
        "field": "keluhan_utama",
        "status": "dilaporkan_pasien",
        "teks": "Demam",
    }
    llm = MockOllama(
        [
            "JSON rusak",
            json.dumps({"items": [item | {"quote_id": "q999"}]}),
            json.dumps({"items": [item, item]}),
        ]
    )
    result = analyze(AnalyzeRequest(segments=[source]), llm, "uji-fiktif")
    assert result.attempts == 3 and not result.manual
    assert len(result.items) == 1 and result.items[0].verdict == "diterima"
    assert result.codes == [] and result.codes_error == "terminology_not_loaded"
    assert llm.released and "gagal validasi" in llm.prompts[1]
    assert "quote_id tidak tersedia" in llm.prompts[-1]


@pytest.mark.parametrize("failed_transport", [True, False])
def test_manual_fallback(failed_transport: bool) -> None:
    llm = MockOllama(["rusak"] * 3, fail=failed_transport)
    result = analyze(AnalyzeRequest(segments=[segment(0, "Uji fiktif.")]), llm, "uji-fiktif")
    assert result.attempts == (1 if failed_transport else 3)
    assert result.manual and not result.items and not result.soap and llm.released


def test_long_input_windows_overlap() -> None:
    chunks = list(windows([segment(i, "a" * 900) for i in range(8)]))
    assert [part.idx for part in chunks[0]] == [0, 1, 2, 3]
    assert chunks[1][0].idx == 3
    assert {part.idx for chunk in chunks for part in chunk} == set(range(8))


def test_extraction_schema_uses_verbatim_quotes() -> None:
    question = segment(0, "Ada sesak?")
    answer = segment(1, "Tidak ada, Dok. Saya masih batuk.", "pasien")
    quotes = evidence_quotes([question, answer])
    schema = extraction_schema(quotes)
    ids = schema["$defs"]["QuoteSelection"]["properties"]["quote_id"]["enum"]
    assert ids == ["q0", "q1", "q2"]
    assert [(quote.text, [s.idx for s in quote.segments]) for quote in quotes.values()] == [
        ("Tidak ada, Dok.", [1]),
        ("Ada sesak? Tidak ada, Dok.", [0, 1]),
        ("Saya masih batuk.", [1]),
    ]
    assert not evidence_quotes([question])


def test_multidrug_continuation_uses_distinct_evidence() -> None:
    source = segment(0, "Clopidogrel 75 miligram dan atorvastatin 20 miligram malam diteruskan.")
    quotes = list(evidence_quotes([source]).values())
    assert [quote.text for quote in quotes] == [
        "Clopidogrel 75 miligram",
        "atorvastatin 20 miligram malam diteruskan.",
    ]
    assert all(quote.segments == (source,) for quote in quotes)
    item = ExtractedItem(
        evidence=quotes[0].text,
        segment_idxs=[0],
        field="obat",
        status="dinyatakan_dokter",
        teks="Clopidogrel 75 mg",
        nama="Clopidogrel 75 mg",
        dosis="75 mg",
    )
    verified = validate(item, {0: source})
    assert verified.nama == "clopidogrel" and verified.verdict == "diterima"
    incorrect = validate(item.model_copy(update={"dosis": "20 mg"}), {0: source})
    assert "dosis_tidak_didukung" in incorrect.reasons
    negative = segment(1, source.text.replace("diteruskan", "tidak diteruskan"))
    assert [quote.text for quote in evidence_quotes([negative]).values()] == [negative.text]


def test_ollama_transport_and_response_limits() -> None:
    seen: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *_args: object) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/api/tags":
                self.reply(200, {"models": [{"name": "fiktif", "digest": "1" * 64}]})
            elif self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "http://127.0.0.1:1")
                self.end_headers()
            else:
                self.reply(200, ["keluaran fiktif tidak sah"])

        def do_POST(self) -> None:
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply(200, {"message": {"content": '{"items":[]}'}})

        def reply(self, status: int, body: object) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            client = OllamaClient(f"http://127.0.0.1:{server.server_port}", "fiktif")
            assert client.identify() == "fiktif@111111111111"
            assert client.generate("instruksi", "teks fiktif", {"type": "object"}) == '{"items":[]}'
            assert str(client.state) == "loaded" and seen[0]["format"] == {"type": "object"}
            with pytest.raises(LLMError, match=r"^ollama_http_error$"):
                client.request("/redirect", None, 2)
            with pytest.raises(LLMError, match=r"^ollama_invalid_response$"):
                client.request("/invalid", None, 2)
            client.unload()
            assert client.state == "unloaded" and seen[-1]["keep_alive"] == 0
        finally:
            server.shutdown()
            thread.join()
