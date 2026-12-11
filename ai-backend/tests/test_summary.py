import json
from typing import Any

import pytest

from app.api.schemas import AnalyzeRequest, AnalyzeSegment
from app.core import summary as summary_module
from app.core.analyze import analyze
from app.core.llm import LLMError
from app.core.summary import CHUNK_CHARACTERS, summarize, unsupported

# Percakapan fiktif.
SEGMENTS = [
    AnalyzeSegment(
        idx=0,
        start_ms=0,
        end_ms=4000,
        speaker="dokter",
        text="Selamat pagi, Bu. Ada keluhan apa?",
    ),
    AnalyzeSegment(
        idx=1,
        start_ms=4000,
        end_ms=9000,
        speaker="pasien",
        text="Kepala pusing sudah 3 hari, dok. Saya punya darah tinggi, minum amlodipin 5 mg.",
    ),
    AnalyzeSegment(
        idx=2,
        start_ms=9000,
        end_ms=14000,
        speaker="dokter",
        text="Tensinya 150/90. Amlodipin diteruskan, kurangi garam, kontrol seminggu lagi.",
    ),
]
GOOD = [
    "Pasien datang dengan keluhan kepala pusing sejak 3 hari",
    "Pasien memiliki riwayat darah tinggi dan minum amlodipin 5 mg",
    "Dokter mencatat tensi 150/90",
    "Dokter meminta amlodipin diteruskan, kurangi garam, dan kontrol seminggu lagi",
]


class Scripted:
    """Penyedia LLM fiktif: ekstraksi kosong, ringkasan dari daftar respons berurutan."""

    def __init__(self, *responses: object) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []
        self.data: list[str] = []
        self.unloaded = False

    def identify(self) -> str:
        return "fiktif@000000000000"

    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
        if not prompt.startswith("# Ringkasan"):
            return json.dumps({"items": []})
        self.prompts.append(prompt)
        self.data.append(data)
        response = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(response, Exception):
            raise response
        return response if isinstance(response, str) else json.dumps({"kalimat": response})

    def unload(self) -> None:
        self.unloaded = True


def forever() -> float:
    return 60.0


def test_faithful_summary_is_accepted() -> None:
    provider = Scripted(GOOD)
    text, status = summarize(SEGMENTS, provider, forever)
    assert status == "ok"
    assert text.startswith("Pasien datang dengan keluhan kepala pusing sejak 3 hari.")
    assert text.count(".") >= 4 and len(provider.prompts) == 1
    # Transkrip dikirim sebagai data, bukan bagian instruksi.
    assert "amlodipin" in provider.data[0] and "amlodipin" not in provider.prompts[0]


@pytest.mark.parametrize(
    ("sentence", "mention"),
    [
        ("Tensi pasien 160/100", "160"),
        ("Pasien minum amlodipin 10 mg", "10"),
        ("Pasien juga minum metformin", "metformin"),
        # Istilah medis yang tidak diucapkan pasien bukan fakta transkrip.
        ("Pasien memiliki riwayat hipertensi", "hipertensi"),
        ("Saturasi 98%", "98"),
    ],
)
def test_unsupported_mentions_trigger_retry(sentence: str, mention: str) -> None:
    provider = Scripted([*GOOD[:2], sentence], GOOD)
    text, status = summarize(SEGMENTS, provider, forever)
    assert status == "ok" and mention not in text
    assert len(provider.prompts) == 2
    assert mention in provider.prompts[1] and "tidak ada di transkrip" in provider.prompts[1]


def test_persistent_unsupported_summary_fails_without_fake_text() -> None:
    provider = Scripted(["Pasien didiagnosis hipertensi dan diberi kaptopril 25 mg"])
    assert summarize(SEGMENTS, provider, forever) == ("", "gagal")
    assert len(provider.prompts) == summary_module.MAX_ATTEMPTS


@pytest.mark.parametrize(
    "failure",
    ["bukan json", json.dumps({"kalimat": []}), json.dumps({"ringkasan": "x"}), LLMError("x")],
)
def test_invalid_or_failed_llm_gives_gagal(failure: object) -> None:
    assert summarize(SEGMENTS, Scripted(failure), forever) == ("", "gagal")


def test_budget_exhausted_gives_gagal() -> None:
    provider = Scripted(GOOD)
    assert summarize(SEGMENTS, provider, lambda: 0.0) == ("", "gagal")
    assert provider.prompts == []


def test_short_conversation_is_empty_without_llm() -> None:
    provider = Scripted(GOOD)
    short = [SEGMENTS[0].model_copy(update={"text": "Selamat pagi, dok."})]
    assert summarize(short, provider, forever) == ("", "kosong")
    assert provider.prompts == []


def test_long_transcript_map_reduce() -> None:
    sentence = "Pasien bilang kepala pusing sejak 3 hari dan minum amlodipin 5 mg. "
    long = [
        segment.model_copy(update={"idx": index, "text": sentence * 40})
        for index, segment in enumerate([SEGMENTS[1]] * 3)
    ]
    assert sum(len(segment.text) for segment in long) > CHUNK_CHARACTERS
    provider = Scripted([GOOD[0], GOOD[1]])
    text, status = summarize(long, provider, forever)
    assert status == "ok" and text
    assert len(provider.data) >= 3
    assert all("bagian" not in json.loads(data) for data in provider.data[:-1] if data[0] == "{")
    assert json.loads(provider.data[-1])["bagian"]


def test_unsupported_ignores_supported_and_spelled_units() -> None:
    source = " ".join(segment.text for segment in SEGMENTS)
    assert unsupported(" ".join(GOOD), source) == []
    assert unsupported("Amlodipin 5 miligram.", source) == []


def test_analyze_adds_summary_only_when_enabled() -> None:
    request = AnalyzeRequest(segments=SEGMENTS)
    plain = analyze(request, Scripted(GOOD), "fiktif")
    assert (plain.summary, plain.summary_status) == ("", "nonaktif")
    provider = Scripted(GOOD)
    result = analyze(request, provider, "fiktif", with_summary=True)
    assert result.summary_status == "ok" and result.summary.startswith("Pasien datang")
    # Ringkasan dibuat sebelum model dilepas dan tidak mengubah hasil ekstraksi.
    assert provider.unloaded and result.items == plain.items and result.soap == plain.soap


def test_analyze_summary_failure_keeps_extraction() -> None:
    result = analyze(
        AnalyzeRequest(segments=SEGMENTS), Scripted(LLMError("x")), "fiktif", with_summary=True
    )
    assert not result.manual and (result.summary, result.summary_status) == ("", "gagal")


def test_manual_fallback_marks_summary_failed() -> None:
    class Down(Scripted):
        def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
            raise LLMError("ollama_unavailable")

    result = analyze(AnalyzeRequest(segments=SEGMENTS), Down(GOOD), "fiktif", with_summary=True)
    assert result.manual and result.summary_status == "gagal" and result.summary == ""
