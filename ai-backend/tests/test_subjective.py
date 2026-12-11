import pytest

from app.api.schemas import ClinicalField, Item, ItemStatus, Verdict
from app.core.analyze import compose_soap
from app.core.subjective import ADMISSION, Period, compose_subjective, parse_period


def item(
    field: ClinicalField,
    status: ItemStatus,
    teks: str,
    evidence: str,
    start_ms: int,
    verdict: Verdict = "diterima",
    reasons: list[str] | None = None,
) -> Item:
    return Item(
        field=field,
        status=status,
        teks=teks,
        evidence=evidence,
        segment_idxs=[start_ms // 1000],
        start_ms=start_ms,
        end_ms=start_ms + 900,
        verdict=verdict,
        reasons=reasons or [],
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Sudah 3 hari, dok.", Period(3, "hari")),
        ("sejak 5 tahun lalu darah tinggi", Period(5, "tahun")),
        ("seminggu yang lalu mulai batuk", Period(1, "minggu")),
        ("2 pekan terakhir susah tidur", Period(2, "minggu")),
        ("kemarin mulai demam", Period(1, "hari")),
        ("kemarin lusa muntah", Period(2, "hari")),
        ("bulan lalu dirawat", Period(1, "bulan")),
        ("sejak kurang lebih 4 hari", Period(4, "hari")),
        # Jam sebelum masuk dan keterangan hari ini masuk blok hari masuk.
        ("2 jam sebelum ke IGD nyeri dada", ADMISSION),
        ("tadi pagi muntah 2 kali", ADMISSION),
        ("hari ini lemas sekali", ADMISSION),
    ],
)
def test_parse_period(text: str, expected: Period) -> None:
    assert parse_period(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "amlodipin 3 kali sehari",  # "sehari" frekuensi, bukan onset
        "anak saya umur 5 tahun",  # usia, bukan onset
        "nyeri 5-10 menit",  # durasi menit
        "tidak ada demam",
    ],
)
def test_parse_period_ignores_non_onset(text: str) -> None:
    assert parse_period(text) is None


def test_period_labels_and_anchor() -> None:
    assert Period(5, "tahun").label("Masuk Rumah Sakit") == "5 Tahun Sebelum Masuk Rumah Sakit"
    assert (
        Period(2, "minggu").label("Datang ke Poliklinik") == "2 Minggu Sebelum Datang ke Poliklinik"
    )
    assert ADMISSION.label("Masuk Rumah Sakit") == "Hari Masuk Rumah Sakit"


def chest_pain_items() -> list[Item]:
    # Percakapan fiktif bergaya Kasus 1 referensi, urutan menurut waktu ucapan.
    return [
        item(
            "riwayat", "dilaporkan_pasien", "darah tinggi", "Sudah 5 tahun darah tinggi, dok.", 1000
        ),
        item(
            "obat",
            "dilaporkan_pasien",
            "amlodipin 5 mg malam",
            "Dikasih amlodipin 5 mg malam.",
            2000,
        ),
        item("riwayat", "dinegasi", "tidak ada kencing manis", "Kencing manis tidak ada.", 3000),
        item(
            "keluhan_lain",
            "dilaporkan_pasien",
            "pegal di dada tengah",
            "3 hari lalu pegal di dada tengah.",
            4000,
        ),
        item("keluhan_lain", "dinegasi", "tidak sesak", "Sesak tidak, dok.", 5000),
        item(
            "keluhan_utama",
            "dilaporkan_pasien",
            "nyeri dada kiri",
            "Tadi 2 jam sebelum ke sini nyeri dada kiri.",
            6000,
        ),
        item("keluhan_lain", "dilaporkan_pasien", "keringat dingin", "Keringat dingin juga.", 7000),
        item("keluhan_lain", "dinegasi", "tidak muntah", "Muntah tidak.", 8000),
        # Rencana dan obat dari dokter tidak masuk S.
        item("obat", "direncanakan", "aspirin", "Kita beri aspirin.", 9000),
    ]


def test_compose_subjective_blocks_order_and_polarity() -> None:
    rows = compose_subjective(chest_pain_items())
    assert [(row.period_order, row.period_label, row.text) for row in rows] == [
        (0, "5 Tahun Sebelum Masuk Rumah Sakit", "Riwayat darah tinggi (+)."),
        (0, "5 Tahun Sebelum Masuk Rumah Sakit", "Pasien mengonsumsi amlodipin 5 mg malam."),
        (0, "5 Tahun Sebelum Masuk Rumah Sakit", "Kencing manis (-)."),
        (1, "3 Hari Sebelum Masuk Rumah Sakit", "Pegal di dada tengah (+)."),
        (1, "3 Hari Sebelum Masuk Rumah Sakit", "Sesak (-)."),
        (2, "Hari Masuk Rumah Sakit", "Pasien datang dengan keluhan nyeri dada kiri (+)."),
        (2, "Hari Masuk Rumah Sakit", "Keringat dingin (+)."),
        (2, "Hari Masuk Rumah Sakit", "Muntah (-)."),
    ]
    assert [row.idx for row in rows] == list(range(len(rows)))
    # Setiap kalimat menaut ke butir sumbernya; rencana (indeks 8) tidak dipakai.
    assert [row.evidence_item_indexes for row in rows] == [[0], [1], [2], [3], [4], [5], [6], [7]]


def test_negatives_grouped_with_all_sources() -> None:
    items = [
        item("keluhan_utama", "dilaporkan_pasien", "demam tinggi", "Demam tinggi sejak 4 hari.", 0),
        item("keluhan_lain", "dinegasi", "tidak batuk", "Batuk tidak.", 1000),
        item(
            "keluhan_lain",
            "dinegasi",
            "pilek disangkal",
            "Pilek juga tidak.",
            2000,
            "ditandai",
            ["x"],
        ),
    ]
    rows = compose_subjective(items)
    assert rows[-1].text == "Batuk (-), pilek (-)."
    assert rows[-1].evidence_item_indexes == [1, 2]
    assert rows[-1].flagged, "butir ditandai tetap tampil dan menandai kalimat"
    assert {row.period_label for row in rows} == {"4 Hari Sebelum Masuk Rumah Sakit"}


def test_negative_phrase_never_gets_plus() -> None:
    # Status bukan dinegasi tetapi teks berbentuk negasi: tanpa penanda, bukan "(+)".
    rows = compose_subjective(
        [item("keluhan_lain", "dilaporkan_pasien", "tidak membaik dengan istirahat", "x", 0)]
    )
    assert rows[0].text == "Tidak membaik dengan istirahat."
    assert "(+)" not in rows[0].text


def test_rejected_and_unsupported_items_are_left_out() -> None:
    items = [
        item("keluhan_utama", "dilaporkan_pasien", "pusing", "Pusing.", 0, "ditolak"),
        item(
            "keluhan_lain",
            "dilaporkan_pasien",
            "mual 3 kali",
            "Mual.",
            1000,
            "ditandai",
            ["angka_tidak_didukung"],
        ),
    ]
    assert compose_subjective(items) == []
    soap = compose_soap(items)
    assert [(row.section, row.text) for row in soap if row.section == "S"] == [
        ("S", "Tidak disebutkan")
    ]


def test_no_new_numbers_or_drugs() -> None:
    rows = compose_subjective(chest_pain_items())
    source = " ".join(entry.teks for entry in chest_pain_items())
    for row in rows:
        for token in row.text.replace("(", " ").replace(")", " ").replace(".", " ").split():
            if any(char.isdigit() for char in token):
                assert token in source, token


def test_compose_soap_routes_patient_medication_to_s_and_keeps_opa() -> None:
    items = [
        *chest_pain_items(),
        item("tanda_vital", "dinyatakan_dokter", "TD 150/90 mmHg", "Tensi 150/90.", 10000),
        item(
            "diagnosis",
            "dinyatakan_dokter",
            "dugaan sindrom koroner akut",
            "Dugaan sindrom koroner.",
            11000,
        ),
    ]
    soap = compose_soap(items, "Datang ke IGD")
    by_section = {section: [row for row in soap if row.section == section] for section in "SOAP"}
    assert by_section["S"][0].period_label == "5 Tahun Sebelum Datang ke IGD"
    assert by_section["S"][-1].period_label == "Hari Datang ke IGD"
    assert [row.text for row in by_section["O"]] == ["TD 150/90 mmHg."]
    assert all(
        row.period_label == "" and row.period_order == 0 for row in soap if row.section != "S"
    )
    # Obat laporan pasien hanya di S; rencana obat dokter di P.
    assert [row.text for row in by_section["P"]] == ["aspirin."]
    assert all("amlodipin" not in row.text for row in by_section["P"])


def test_untimed_items_default_to_admission() -> None:
    rows = compose_subjective(
        [item("keluhan_utama", "dilaporkan_pasien", "Batuk berdahak", "x", 0)]
    )
    assert [(row.period_label, row.text) for row in rows] == [
        ("Hari Masuk Rumah Sakit", "Pasien datang dengan keluhan batuk berdahak (+).")
    ]


def test_mid_phrase_negation_is_not_double_negated() -> None:
    rows = compose_subjective(
        [
            item("keluhan_lain", "dinegasi", "dada tidak nyeri", "Dada tidak nyeri.", 0),
            item("keluhan_lain", "dinegasi", "istirahat juga tidak membaik", "x", 1000),
            item("keluhan_lain", "dinegasi", "tidak demam", "Tidak demam.", 2000),
        ]
    )
    assert [row.text for row in rows] == [
        "Dada tidak nyeri.",
        "Istirahat juga tidak membaik.",
        "Demam (-).",
    ]


def test_reference_set_gate() -> None:
    # Gerbang Revisi C: nol fakta halusinasi dan format patuh di semua kasus referensi fiktif.
    import json

    from eval.run_subjective import DATASET, score_case, summarize

    cases = [score_case(case) for case in json.loads(DATASET.read_text(encoding="utf-8"))["cases"]]
    assert {case["split"] for case in cases} == {"train", "validation"}
    for split in ("train", "validation"):
        summary = summarize([case for case in cases if case["split"] == split])
        assert summary["halusinasi"] == 0, split
        assert summary["kepatuhan_format"] == 1.0, split
        assert summary["akurasi_urutan_pasangan"] == 1.0, split
