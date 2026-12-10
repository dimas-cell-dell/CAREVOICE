from pathlib import Path

from app.api.schemas import Item
from eval.run_eval import (
    GoldCase,
    GoldItem,
    Observation,
    fixture_observation,
    load_gold,
    match_items_normalized,
    score,
)

ROOT = Path(__file__).resolve().parents[1]
STRICT_SNAPSHOT = {
    "cases": 1,
    "cer": 0.0,
    "codes_by_system": {"LOINC": {"count": 1, "top_1": 1.0, "top_5": 1.0}},
    "codes_top_1": 1.0,
    "codes_top_5": 1.0,
    "confidence_count": 0,
    "confidence_ece": None,
    "item_precision": 1.0,
    "item_recall": 1.0,
    "items_by_field": {"penunjang": {"precision": 1.0, "recall": 1.0}},
    "missed_recall": 1.0,
    "omission_rate": 0.0,
    "soap_unsupported_auto": 0.0,
    "soap_unsupported_reviewed": None,
    "vram_peak_mib": None,
    "wer": 0.0,
}


def item(field: str, status: str, teks: str, evidence: str) -> Item:
    return Item.model_validate(
        {
            "field": field,
            "status": status,
            "teks": teks,
            "nama": "",
            "dosis": "",
            "evidence": evidence,
            "segment_idxs": [0],
            "start_ms": 0,
            "end_ms": 1000,
            "verdict": "diterima",
            "reasons": [],
        }
    )


def case(*gold_items: GoldItem) -> GoldCase:
    return GoldCase(
        id="FIKTIF-METRIK",
        specialty="penyakit_dalam",
        transcript="t",
        duration_seconds=1,
        items=list(gold_items),
        codes=[],
        omitted_mentions=[],
    )


def observation(*items: Item, mixed: bool = False) -> Observation:
    result = fixture_observation().result.model_copy(update={"items": list(items), "codes": []})
    return Observation(id="FIKTIF-METRIK", transcript="t", result=result, mixed_channel=mixed)


def test_strict_metrics_unchanged() -> None:
    metrics = score(load_gold(ROOT / "eval/datasets/gold_cpu_fiktif.json"), [fixture_observation()])
    assert {key: metrics[key] for key in STRICT_SNAPSHOT} == STRICT_SNAPSHOT
    assert metrics["failures"] == []


def test_norm_matches_spoken_number() -> None:
    gold = case(
        GoldItem(
            field="tanda_vital",
            status="dinyatakan_dokter",
            text="TD 158/90",
            evidence="tekanan darah seratus lima puluh delapan per sembilan puluh",
        )
    )
    found = observation(
        item(
            "tanda_vital",
            "dinyatakan_dokter",
            "tekanan darah seratus lima puluh delapan per sembilan puluh",
            "Tensinya, tekanan darah 158/90 mmHg.",
        )
    )
    assert match_items_normalized(gold, found) == {0: 0}
    metrics = score([gold], [found])
    assert metrics["item_recall"] == 0.0
    assert metrics["item_recall_norm"] == 1.0


def test_norm_rejects_wrong_status() -> None:
    gold = case(
        GoldItem(
            field="keluhan_lain",
            status="dinegasi",
            text="tidak ada nyeri dada",
            evidence="Tidak ada nyeri dada",
        )
    )
    found = observation(
        item("keluhan_lain", "dinyatakan_dokter", "tidak ada nyeri dada", "Tidak ada nyeri dada.")
    )
    assert match_items_normalized(gold, found) == {}


def test_norm_relaxes_speaker_only_on_mixed_channel() -> None:
    gold = case(
        GoldItem(
            field="tanda_vital",
            status="dinyatakan_dokter",
            text="nadi 84 kali per menit",
            evidence="Nadi delapan puluh empat kali per menit",
        )
    )
    reported = item(
        "tanda_vital", "dilaporkan_pasien", "nadi 84 kali per menit", "Nadi 84 kali per menit."
    )
    assert match_items_normalized(gold, observation(reported)) == {}
    assert match_items_normalized(gold, observation(reported, mixed=True)) == {0: 0}
    metrics = score([gold], [observation(reported, mixed=True)])
    assert metrics["status_relaxed_norm"] == 1


def test_norm_is_one_to_one() -> None:
    gold = case(
        GoldItem(
            field="keluhan_lain",
            status="dinegasi",
            text="tidak muntah",
            evidence="Tidak muntah",
        ),
        GoldItem(
            field="keluhan_lain",
            status="dinegasi",
            text="tidak muntah",
            evidence="Tidak muntah",
        ),
    )
    found = observation(item("keluhan_lain", "dinegasi", "tidak muntah", "Tidak muntah."))
    assert len(match_items_normalized(gold, found)) == 1


def test_soap_evidence_accepts_service_normalized_transcript() -> None:
    from app.api.schemas import SOAPSentence

    evidence = "Tensinya 158/96 mmHg"
    result = fixture_observation().result.model_copy(
        update={
            "items": [item("tanda_vital", "dinyatakan_dokter", "tensi 158/96 mmHg", evidence)],
            "soap": [
                SOAPSentence(
                    section="O", idx=0, text="tensi 158/96 mmHg.", evidence_item_indexes=[0]
                )
            ],
            "codes": [],
        }
    )
    spoken = "Tensinya seratus lima puluh delapan per sembilan puluh enam milimeter air raksa."
    found = Observation(id="FIKTIF-METRIK", transcript=spoken, result=result)
    assert score([case()], [found])["soap_unsupported_auto"] == 0.0
    fabricated = found.model_copy(update={"transcript": "Pasien datang kontrol."})
    assert score([case()], [fabricated])["soap_unsupported_auto"] == 1.0
