import pytest

from app.api.schemas import AnalyzeSegment, ClinicalField, ItemStatus, Speaker
from app.core.validate import ExtractedItem, validate


def check(
    text: str,
    field: ClinicalField,
    status: ItemStatus,
    teks: str,
    speaker: Speaker = "dokter",
) -> tuple[str, str, list[str]]:
    source = AnalyzeSegment(idx=0, start_ms=0, end_ms=1000, speaker=speaker, text=text)
    item = validate(
        ExtractedItem(field=field, status=status, teks=teks, evidence=text, segment_idxs=[0]),
        {0: source},
    )
    return item.field, item.status, item.reasons


def test_doctor_segment_sets_doctor_status() -> None:
    field, status, reasons = check(
        "Nadi tercatat 80 kali per menit.",
        "tanda_vital",
        "dilaporkan_pasien",
        "nadi 80 kali per menit",
    )
    assert (field, status, reasons) == ("tanda_vital", "dinyatakan_dokter", [])


def test_unknown_speaker_keeps_patient_status() -> None:
    assert (
        check(
            "Nadi tercatat 80 kali per menit.",
            "tanda_vital",
            "dilaporkan_pasien",
            "nadi 80 kali per menit",
            "tidak_diketahui",
        )[1]
        == "dilaporkan_pasien"
    )


@pytest.mark.parametrize(
    ("text", "field", "teks"),
    [
        (
            "Saya catat rencana meninjau catatan rumah saat kunjungan berikutnya.",
            "rencana",
            "meninjau catatan rumah saat kunjungan berikutnya",
        ),
        (
            "Saya catat rencana memeriksa darah lengkap dan meninjau hasil setelah tersedia.",
            "penunjang",
            "memeriksa darah lengkap",
        ),
        (
            "Simulasi ini mencatat tes posisi sebagai rencana pemeriksaan.",
            "penunjang",
            "tes posisi sebagai rencana pemeriksaan",
        ),
        (
            "Saya catat spirometri sebagai pemeriksaan yang dipertimbangkan.",
            "penunjang",
            "spirometri sebagai pemeriksaan yang dipertimbangkan",
        ),
    ],
)
def test_plans_are_planned(text: str, field: ClinicalField, teks: str) -> None:
    assert check(text, field, "dinyatakan_dokter", teks)[1] == "direncanakan"


@pytest.mark.parametrize(
    ("text", "teks"),
    [
        ("Hemoglobin A1c 8,2%.", "hemoglobin A1c 8,2%"),
        ("Kreatinin pada hasil bulan lalu 1,1 mg/dL.", "kreatinin bulan lalu 1,1 mg/dL"),
        ("Nilai asam urat yang Anda bawa 7,4 mg/dL dari bulan lalu.", "asam urat 7,4 mg/dL"),
    ],
)
def test_lab_values_are_supporting_tests(text: str, teks: str) -> None:
    assert check(text, "tanda_vital", "dinyatakan_dokter", teks)[0] == "penunjang"


def test_vital_without_measurement_is_not_vital() -> None:
    assert check(
        "Aku tidak kesulitan bernapas.",
        "tanda_vital",
        "dilaporkan_pasien",
        "tidak kesulitan bernapas",
        "pasien",
    )[:2] == ("keluhan_lain", "dinegasi")
    assert (
        check(
            "Skala nyeri yang kamu sebut adalah 4 dari 10 saat tangan diam.",
            "tanda_vital",
            "dinyatakan_dokter",
            "skala nyeri 4 dari 10 saat tangan diam",
        )[0]
        == "pemeriksaan_fisik"
    )
    assert (
        check("Berat badan 32 kg.", "tanda_vital", "dinyatakan_dokter", "berat badan 32 kg")[0]
        == "tanda_vital"
    )


def test_denied_history_is_negated() -> None:
    assert (
        check(
            "Belum pernah operasi punggung.",
            "riwayat",
            "dilaporkan_pasien",
            "belum pernah operasi punggung",
            "pasien",
        )[1]
        == "dinegasi"
    )
    assert (
        check(
            "Ayah pernah berobat karena tekanan darah tinggi.",
            "riwayat",
            "dilaporkan_pasien",
            "ayah pernah berobat karena tekanan darah tinggi",
            "pasien",
        )[1]
        == "dilaporkan_pasien"
    )


@pytest.mark.parametrize(
    ("text", "field", "teks", "expected"),
    [
        ("Aku tidak merasa sesak.", "keluhan_utama", "tidak merasa sesak", "keluhan_lain"),
        (
            "Tidak ada dahak berdarah dan tidak ada demam.",
            "riwayat",
            "tidak ada dahak berdarah",
            "keluhan_lain",
        ),
        (
            "Saya tidak pernah mendapat diagnosis gangguan irama.",
            "keluhan_utama",
            "tidak pernah mendapat diagnosis gangguan irama",
            "riwayat",
        ),
        (
            "Belum pernah operasi punggung.",
            "riwayat",
            "belum pernah operasi punggung",
            "riwayat",
        ),
        (
            "Aku tidak demam dan tidak pernah batuk darah.",
            "alergi",
            "tidak demam dan tidak pernah batuk darah",
            "keluhan_lain",
        ),
        ("Tidak ada alergi obat yang saya ketahui.", "alergi", "tidak ada alergi obat", "alergi"),
    ],
)
def test_negated_items_land_in_symptom_or_history(
    text: str, field: ClinicalField, teks: str, expected: str
) -> None:
    result = check(text, field, "dinegasi", teks, "pasien")
    assert result[:2] == (expected, "dinegasi"), result


def test_physical_exam_with_measurements_is_reclassified() -> None:
    assert (
        check(
            "Catatan rumah kemarin pagi 130/80.",
            "pemeriksaan_fisik",
            "dinyatakan_dokter",
            "catatan rumah kemarin pagi 130/80",
        )[0]
        == "tanda_vital"
    )
    assert (
        check(
            "Pada kertas pekan ini 1,3 mg/dL.",
            "pemeriksaan_fisik",
            "dinyatakan_dokter",
            "pada kertas pekan ini 1,3 mg/dL",
        )[0]
        == "penunjang"
    )
    assert (
        check(
            "Kekuatan genggam kanan 4 dari 5.",
            "pemeriksaan_fisik",
            "dinyatakan_dokter",
            "kekuatan genggam kanan 4 dari 5",
        )[0]
        == "pemeriksaan_fisik"
    )


def test_enclitic_suffix_does_not_break_support() -> None:
    reasons = check(
        "Kita cek darah lengkap dulu ya, Bu, untuk melihat trombositnya.",
        "penunjang",
        "direncanakan",
        "cek darah lengkap untuk melihat trombosit",
    )[2]
    assert "teks_tidak_didukung" not in reasons
    assert (
        check(
            "Perutku kadang terasa sakit dekat pusar.",
            "keluhan_utama",
            "dilaporkan_pasien",
            "perut kadang terasa sakit dekat pusar",
            "pasien",
        )[2]
        == []
    )
    # Kata lain tetap harus didukung.
    assert (
        "teks_tidak_didukung"
        in check(
            "Kita cek darah lengkap dulu ya, Bu.",
            "penunjang",
            "direncanakan",
            "cek darah lengkap dan trombosit",
        )[2]
    )
