import json
from collections import Counter
from pathlib import Path

import pytest

from app.core.validate import normalize
from eval.run_eval import GoldCase, load_gold

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "eval" / "datasets" / "gold30_draft.json"
SPLIT = ROOT / "eval" / "datasets" / "split30.json"
MANIFEST = ROOT.parent / "Dataset-MedVoice-30" / "manifest.jsonl"


def test_gold30_valid() -> None:
    payload = json.loads(GOLD.read_text(encoding="utf-8"))
    assert payload["review_status"] == "draft_gold_unreviewed"
    cases = load_gold(GOLD)
    assert len(cases) == 30
    assert len({case.id for case in cases}) == 30
    assert all(isinstance(case, GoldCase) and case.items for case in cases)
    assert Counter(case.specialty for case in cases) == {
        "penyakit_dalam": 10,
        "anak": 10,
        "saraf": 10,
    }
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    assert sorted(split) == sorted(case.id for case in cases)
    if MANIFEST.is_file():
        rows = [json.loads(line) for line in MANIFEST.read_text(encoding="utf-8").splitlines()]
        assert sorted(row["id"] for row in rows) == sorted(case.id for case in cases)


def test_gold30_evidence_verbatim() -> None:
    for case in load_gold(GOLD):
        transcript = f" {normalize(case.transcript)} "
        for item in case.items:
            assert f" {normalize(item.evidence)} " in transcript, (case.id, item.evidence)


def test_gold30_split_matches_manifest() -> None:
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    assert Counter(split.values()) == {"train": 18, "validation": 6, "test": 6}
    if not MANIFEST.is_file():
        pytest.skip("Dataset-MedVoice-30 tidak tersedia di mesin ini")
    rows = [json.loads(line) for line in MANIFEST.read_text(encoding="utf-8").splitlines()]
    assert {row["id"]: row["split"] for row in rows} == split


def test_gold_loader_accepts_legacy_list() -> None:
    cases = load_gold(ROOT / "eval" / "datasets" / "gold_cpu_fiktif.json")
    assert [case.id for case in cases] == ["FIKTIF-CPU-001"]


def test_specialty_alias_saraf_jantung() -> None:
    case = GoldCase.model_validate(
        {
            "id": "X",
            "specialty": "saraf_jantung",
            "transcript": "t",
            "duration_seconds": 1,
            "items": [],
            "codes": [],
            "omitted_mentions": [],
        }
    )
    assert case.specialty == "saraf"
