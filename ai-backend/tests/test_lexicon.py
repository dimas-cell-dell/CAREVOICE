import json
from pathlib import Path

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


def test_lexicon_tolerates_bom(tmp_path: Path) -> None:
    import pytest

    patch = pytest.MonkeyPatch()
    (tmp_path / "contoh.json").write_text('{"a": 1}', encoding="utf-8-sig")
    patch.setattr(lexicon, "FOLDER", tmp_path)
    try:
        assert lexicon.load("contoh") == {"a": 1}
    finally:
        patch.undo()
