import json
import time
from typing import Any

from app.api.schemas import AnalyzeRequest, AnalyzeSegment, Speaker
from app.core.analyze import analyze


def segment(idx: int, text: str, speaker: Speaker = "dokter") -> AnalyzeSegment:
    return AnalyzeSegment(
        idx=idx, start_ms=idx * 1000, end_ms=(idx + 1) * 1000, speaker=speaker, text=text
    )


class QuotePicker:
    """LLM tiruan: memilih kutipan yang teksnya persis sama dengan `quote`."""

    def __init__(self, picks: list[dict[str, str]]) -> None:
        self.picks = picks

    def identify(self) -> str:
        return "tiruan-fiktif"

    def unload(self) -> None:
        return None

    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
        quotes = {row["text"]: row["quote_id"] for row in json.loads(data)}
        items = []
        for pick in self.picks:
            if pick["quote"] in quotes:
                fields = {key: value for key, value in pick.items() if key != "quote"}
                items.append({"quote_id": quotes[pick["quote"]], **fields})
        return json.dumps({"items": items})


def test_bp_quote_points_to_answer() -> None:
    # Model menunjuk kalimat sebelum angka tekanan darah; layanan harus menjangkar ulang.
    source = segment(
        0,
        "Baik, saya periksa dulu ya. Tensinya seratus lima puluh delapan per sembilan puluh "
        "enam, nadi delapan puluh empat kali per menit.",
        "tidak_diketahui",
    )
    llm = QuotePicker(
        [
            {
                "quote": "Baik, saya periksa dulu ya.",
                "field": "tanda_vital",
                "status": "dilaporkan_pasien",
                "teks": "Tensinya 158/96",
            }
        ]
    )
    result = analyze(AnalyzeRequest(segments=[source]), llm, "uji")
    [item] = result.items
    assert "158/96" in item.evidence
    assert "angka_tidak_didukung" not in item.reasons
    assert "teks_tidak_didukung" not in item.reasons
    assert any("158/96" in sentence.text for sentence in result.soap)


def test_negation_across_turns() -> None:
    question = segment(0, "Ada nyeri dada?")
    answer = segment(1, "Tidak.", "pasien")
    for quote in ("Ada nyeri dada? Tidak.", "Tidak."):
        llm = QuotePicker(
            [
                {
                    "quote": quote,
                    "field": "keluhan_lain",
                    "status": "dinegasi",
                    "teks": "tidak ada nyeri dada",
                }
            ]
        )
        result = analyze(AnalyzeRequest(segments=[question, answer]), llm, "uji")
        [item] = result.items
        assert item.status == "dinegasi"
        assert item.evidence == "Ada nyeri dada? Tidak"
        assert item.segment_idxs == [0, 1]
        assert item.verdict == "diterima", item.reasons


def test_allergy_fact_in_second_answer_sentence() -> None:
    question = segment(0, "Ada alergi obat, Pak?")
    answer = segment(1, "Ada, Dok. Dulu gatal-gatal setelah minum amoksisilin.", "pasien")
    llm = QuotePicker(
        [
            {
                "quote": "Ada alergi obat, Pak? Ada, Dok.",
                "field": "alergi",
                "status": "dilaporkan_pasien",
                "teks": "gatal-gatal setelah minum amoksisilin",
            }
        ]
    )
    result = analyze(AnalyzeRequest(segments=[question, answer]), llm, "uji")
    [item] = result.items
    assert "amoksisilin" in item.evidence
    assert item.verdict == "diterima", item.reasons


def test_reanchor_keeps_supported_choice() -> None:
    # Kutipan yang sudah mendukung butir tidak dipindah walau ada kutipan lain yang mirip.
    first = segment(0, "Tensinya 158 per 96. Target tensinya di bawah 130 per 80.")
    llm = QuotePicker(
        [
            {
                "quote": "Target tensinya di bawah 130/80.",
                "field": "rencana",
                "status": "direncanakan",
                "teks": "target tensinya di bawah 130/80",
            }
        ]
    )
    result = analyze(AnalyzeRequest(segments=[first]), llm, "uji")
    [item] = result.items
    assert item.evidence == "Target tensinya di bawah 130/80"


def test_unsupported_item_without_better_quote_stays_flagged() -> None:
    source = segment(0, "Pasien datang kontrol rutin.", "pasien")
    llm = QuotePicker(
        [
            {
                "quote": "Pasien datang kontrol rutin.",
                "field": "tanda_vital",
                "status": "dilaporkan_pasien",
                "teks": "suhu 39 derajat",
            }
        ]
    )
    result = analyze(AnalyzeRequest(segments=[source]), llm, "uji")
    [item] = result.items
    assert "angka_tidak_didukung" in item.reasons


class HeldOllama(QuotePicker):
    """LLM tiruan yang menahan respons seperti Ollama dingin atau macet."""

    def __init__(self, hold: float) -> None:
        super().__init__([])
        self.hold = hold
        self.released = False

    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
        time.sleep(self.hold)
        return json.dumps({"items": []})

    def unload(self) -> None:
        self.released = True


def test_ollama_timeout_falls_back_to_manual() -> None:
    llm = HeldOllama(hold=5)
    started = time.monotonic()
    result = analyze(
        AnalyzeRequest(segments=[segment(0, "Pasien demam tiga hari.", "pasien")]),
        llm,
        "uji",
        budget_seconds=0.5,
    )
    elapsed = time.monotonic() - started
    assert result.manual and not result.items
    assert elapsed < 1.5
    assert llm.released


class WindowVariant(QuotePicker):
    """Mengembalikan satu butir per kutipan; urutan kata dibalik pada jendela ganjil."""

    def __init__(self) -> None:
        super().__init__([])
        self.calls = 0

    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
        self.calls += 1
        items = []
        for row in json.loads(data):
            words = row["text"].rstrip(".").split()
            if self.calls % 2 == 0:
                words = list(reversed(words))
            items.append(
                {
                    "quote_id": row["quote_id"],
                    "field": "keluhan_lain",
                    "status": "dilaporkan_pasien",
                    "teks": " ".join(words),
                }
            )
        return json.dumps({"items": items})


def test_overlapping_windows_no_duplicates() -> None:
    names = "batuk pilek pusing mual lemas gatal kebas pegal haus lapar".split()
    source = [
        segment(i, f"Pasien merasa {names[i % 10]} nomor {i + 1}.", "pasien") for i in range(25)
    ]
    llm = WindowVariant()
    result = analyze(AnalyzeRequest(segments=source), llm, "uji")
    assert llm.calls >= 3
    per_segment: dict[int, int] = {}
    for item in result.items:
        for idx in item.segment_idxs:
            per_segment[idx] = per_segment.get(idx, 0) + 1
    assert per_segment == {i: 1 for i in range(25)}


def test_speaker_correction_last_value_wins() -> None:
    source = segment(
        0, "Amlodipin sekali sehari, eh, maksud saya dua kali sehari.", "tidak_diketahui"
    )
    quote = "Amlodipin sekali sehari, eh, maksud saya 2 kali sehari."
    llm = QuotePicker(
        [
            {
                "quote": quote,
                "field": "obat",
                "status": "dilaporkan_pasien",
                "teks": "Amlodipin sekali sehari",
                "nama": "amlodipin",
                "dosis": "sekali sehari",
            },
            {
                "quote": quote,
                "field": "obat",
                "status": "dilaporkan_pasien",
                "teks": "Amlodipin 2 kali sehari",
                "nama": "amlodipin",
                "dosis": "2 kali sehari",
            },
        ]
    )
    result = analyze(AnalyzeRequest(segments=[source]), llm, "uji")
    final = [item for item in result.items if item.dosis == "2x/hari"]
    old = [item for item in result.items if item.dosis == "1x/hari"]
    assert len(final) == 1 and final[0].verdict == "diterima", final
    assert len(old) == 1 and old[0].verdict != "diterima"
    assert "nilai_dikoreksi" in old[0].reasons
    assert not any("sekali" in row.text for row in result.soap)


def test_correction_with_bukan_keeps_first_value() -> None:
    source = segment(0, "Saya minum amlodipin sekali sehari, bukan dua kali.", "pasien")
    quote = "Saya minum amlodipin sekali sehari, bukan 2 kali."
    llm = QuotePicker(
        [
            {
                "quote": quote,
                "field": "obat",
                "status": "dilaporkan_pasien",
                "teks": "amlodipin 2 kali",
                "nama": "amlodipin",
                "dosis": "2 kali sehari",
            },
            {
                "quote": quote,
                "field": "obat",
                "status": "dilaporkan_pasien",
                "teks": "amlodipin sekali sehari",
                "nama": "amlodipin",
                "dosis": "sekali sehari",
            },
        ]
    )
    result = analyze(AnalyzeRequest(segments=[source]), llm, "uji")
    by_dose = {item.dosis: item for item in result.items}
    assert by_dose["1x/hari"].verdict == "diterima", by_dose["1x/hari"].reasons
    assert "nilai_dikoreksi" in by_dose["2x/hari"].reasons


def test_prompt_examples_not_from_eval() -> None:
    import re
    from pathlib import Path

    from app.core.analyze import PROMPTS
    from app.core.validate import normalize

    root = Path(__file__).resolve().parents[1]
    corpus = [
        normalize(row["text"])
        for scenario in json.loads(
            (root / "eval/datasets/scenarios_fiktif.json").read_text(encoding="utf-8")
        )
        for row in scenario["segments"]
    ]
    gold = json.loads((root / "eval/datasets/gold30_draft.json").read_text(encoding="utf-8"))
    corpus += [normalize(case["transcript"]) for case in gold["cases"]]
    haystack = " | ".join(corpus)
    examples = re.findall(r'"text":"([^"]+)"', PROMPTS["v2"])
    assert len(examples) >= 5
    for example in examples:
        for sentence in re.split(r"(?<=[.?!])\s+", example):
            words = normalize(sentence)
            if len(words.split()) >= 4:
                assert words not in haystack, sentence


def test_prompt_v2_selectable() -> None:
    from app.core.analyze import PROMPT_VERSIONS

    llm = QuotePicker([])
    result = analyze(
        AnalyzeRequest(segments=[segment(0, "Pasien demam.", "pasien")]),
        llm,
        "uji",
        prompt_name="v2",
    )
    assert result.prompt_version == PROMPT_VERSIONS["v2"] != PROMPT_VERSIONS["v1"]


def test_llm_prime_loads_and_releases_model() -> None:
    from app.core.llm import OllamaClient

    calls: list[tuple[str, dict[str, Any] | None]] = []
    client = OllamaClient("http://127.0.0.1:11434", "fiktif")

    def record(path: str, payload: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
        calls.append((path, payload))
        return {}

    client.request = record  # type: ignore[method-assign]
    client.state = "loaded"
    client.prime()
    assert calls == [
        ("/api/generate", {"model": "fiktif", "prompt": "", "keep_alive": 0, "stream": False})
    ]
    assert str(client.state) == "unloaded"


class SlowWindows(WindowVariant):
    """Setiap panggilan menunggu 0,3 detik; urutan kata tetap agar hasil dapat dibandingkan."""

    def generate(self, prompt: str, data: str, schema: dict[str, Any]) -> str:
        time.sleep(0.3)
        rows = json.loads(data)
        return json.dumps(
            {
                "items": [
                    {
                        "quote_id": row["quote_id"],
                        "field": "keluhan_lain",
                        "status": "dilaporkan_pasien",
                        "teks": row["text"].rstrip("."),
                    }
                    for row in rows
                ]
            }
        )


def test_parallel_windows_match_sequential_and_are_faster() -> None:
    names = "batuk pilek pusing mual lemas gatal kebas pegal haus lapar".split()
    source = [
        segment(i, f"Pasien merasa {names[i % 10]} nomor {i + 1}.", "pasien") for i in range(25)
    ]
    started = time.monotonic()
    sequential = analyze(AnalyzeRequest(segments=source), SlowWindows(), "uji")
    middle = time.monotonic()
    parallel = analyze(AnalyzeRequest(segments=source), SlowWindows(), "uji", parallel=3)
    ended = time.monotonic()
    assert [item.model_dump() for item in parallel.items] == [
        item.model_dump() for item in sequential.items
    ]
    assert ended - middle < (middle - started) * 0.7


def test_allergy_whole_answer_written_on_short_quote() -> None:
    question = segment(0, "Ada alergi obat, Pak?")
    answer = segment(1, "Ada, dok. Dulu gatal-gatal setelah minum amoksisilin.", "tidak_diketahui")
    llm = QuotePicker(
        [
            {
                "quote": "Ada alergi obat, Pak? Ada, dok.",
                "field": "alergi",
                "status": "dilaporkan_pasien",
                "teks": "Ada, dok. Dulu gatal-gatal setelah minum amoksisilin.",
            }
        ]
    )
    result = analyze(AnalyzeRequest(segments=[question, answer]), llm, "uji")
    [item] = result.items
    assert "amoksisilin" in item.evidence
    assert item.verdict == "diterima", item.reasons
