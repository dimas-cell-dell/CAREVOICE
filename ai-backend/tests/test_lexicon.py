import json
from pathlib import Path

import pytest

from app.core import lexicon
from app.core.stt import MEDICAL_TERMS
from app.core.validate import DRUGS, VOCAB

FOLDER = Path(__file__).resolve().parents[1] / "app" / "lexicon"


def test_lexicon_loads_and_unique() -> None:
    for path in FOLDER.glob("*.json"):
        pairs = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=list)
        keys = [key.casefold() for key, _ in pairs]
        assert len(keys) == len(set(keys)), path.name
    assert {"amlodipin", "parasetamol", "clopidogrel"} <= set(lexicon.GENERIC_DRUGS)
    assert lexicon.BRAND_TO_GENERIC["panadol"] == "parasetamol"
    assert lexicon.LAY_TO_MEDICAL["darah tinggi"] == "hipertensi"
    assert all(generic in lexicon.GENERIC_DRUGS for generic in lexicon.BRAND_TO_GENERIC.values())


def test_validator_uses_lexicon() -> None:
    for name in ("klopidogrel", "Panadol", "amlodipine", "omeprazol"):
        assert DRUGS.fullmatch(name.casefold()), name
    assert VOCAB.search("hasil HbA1c dan GDP")
    assert VOCAB.search("rencana elektrokardiogram")


def test_whisper_prompt_is_bounded() -> None:
    assert "amlodipin" in MEDICAL_TERMS and "parasetamol" in MEDICAL_TERMS
    assert len(MEDICAL_TERMS) <= 600


def test_hotwords_v2_prioritized_and_whole_terms() -> None:
    from app.core.stt import HOTWORDS_LIMIT, hotwords_v2

    text = hotwords_v2()
    terms = text.split(", ")
    sources = {
        term.casefold()
        for term in (
            *lexicon.WHISPER_EXTRA_TERMS,
            *lexicon.WHISPER_TERMS,
            *lexicon.GENERIC_DRUGS,
            *lexicon.BRAND_TO_GENERIC,
        )
    }
    # Tidak ada istilah terpenggal dan tidak ada duplikat.
    assert all(term.casefold() in sources for term in terms)
    assert len({term.casefold() for term in terms}) == len(terms)
    assert len(text) <= HOTWORDS_LIMIT
    # Istilah yang terbukti salah dengar berada di depan.
    assert terms[: len(lexicon.WHISPER_EXTRA_TERMS)] == list(lexicon.WHISPER_EXTRA_TERMS)
    assert {"gatal-gatal", "persen", "amlodipin"} <= set(terms)


def test_initial_prompt_v2_is_natural_sentence() -> None:
    prompt = lexicon.WHISPER_PROMPT_V2
    assert prompt.endswith(".") and 40 <= len(prompt) <= 400
    # Kalimat gaya bicara, bukan daftar istilah, dan tanpa angka yang bisa terbawa ke transkrip.
    assert prompt.count(",") < 8 and not any(ch.isdigit() for ch in prompt)


@pytest.mark.parametrize(
    ("heard", "expected"),
    [
        (
            "Badan datal-datal setelah minum amoksisilin.",
            "Badan gatal-gatal setelah minum amoksisilin.",
        ),
        ("Datal-datal, dok.", "Gatal-gatal, dok."),
        ("tidak datal-datal", "tidak gatal-gatal"),
    ],
)
def test_correct_misheard(heard: str, expected: str) -> None:
    assert lexicon.correct_misheard(heard) == expected


@pytest.mark.parametrize(
    "text",
    ["data lab", "gatal-gatal di kaki kiri", "tidak gatal", "datalnya", "metadata-datal"],
)
def test_correct_misheard_leaves_other_words(text: str) -> None:
    assert lexicon.correct_misheard(text) == text


def test_lexicon_tolerates_bom(tmp_path: Path) -> None:
    import pytest

    patch = pytest.MonkeyPatch()
    (tmp_path / "contoh.json").write_text('{"a": 1}', encoding="utf-8-sig")
    patch.setattr(lexicon, "FOLDER", tmp_path)
    try:
        assert lexicon.load("contoh") == {"a": 1}
    finally:
        patch.undo()
