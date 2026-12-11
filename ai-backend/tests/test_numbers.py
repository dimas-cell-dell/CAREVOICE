import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.core.numbers import normalize_spoken


@pytest.mark.parametrize(
    ("spoken", "expected"),
    [
        ("tensi seratus lima puluh delapan per sembilan puluh", "tensi 158/90"),
        ("suhu tiga puluh delapan koma lima derajat", "suhu 38,5 °C"),
        ("amlodipin sepuluh miligram", "amlodipin 10 mg"),
        ("dua ribu dua puluh enam", "2026"),
        ("satu-satunya keluhan", "satu-satunya keluhan"),
        (
            "tekanan darah seratus lima puluh delapan per sembilan puluh enam milimeter air raksa.",
            "tekanan darah 158/96 mmHg.",
        ),
        ("Nadi delapan puluh empat kali per menit.", "Nadi 84 kali per menit."),
        ("Hemoglobin A satu C delapan koma dua persen.", "Hemoglobin A1c 8,2%."),
        (
            "Gula darah puasa seratus enam puluh dua miligram per desiliter.",
            "Gula darah puasa 162 mg/dL.",
        ),
        ("hemoglobin sebelas koma empat gram per desiliter", "hemoglobin 11,4 g/dL"),
        ("tiga puluh enam koma delapan derajat Celsius", "36,8 °C"),
        ("Berat badan tiga puluh dua kilogram", "Berat badan 32 kg"),
        ("Tinggi seratus empat puluh enam sentimeter", "Tinggi 146 cm"),
        ("seratus enam per tujuh puluh", "106/70"),
        ("metformin lima ratus miligram dua kali sehari", "metformin 500 mg 2 kali sehari"),
        ("empat dari lima", "4 dari 5"),
        ("lima belas menit", "15 menit"),
        ("sebelas kali", "11 kali"),
        ("seribu dua ratus", "1200"),
        ("satu koma satu miligram per desiliter", "1,1 mg/dL"),
        ("salah satu obat", "salah satu obat"),
        ("satu per satu", "satu per satu"),
        ("kira-kira dua pekan lalu", "kira-kira 2 pekan lalu"),
        ("dua-duanya", "dua-duanya"),
        ("sembilan puluh delapan persen", "98%"),
        ("Tensinya 158 per 96, nadi 84.", "Tensinya 158/96, nadi 84."),
        ("10 miligram", "10 mg"),
        ("dua per tiga", "2 per 3"),
        ("Lima puluh tahun", "50 tahun"),
        ("derajat kemiringan dua", "derajat kemiringan 2"),
        ("tensi seratus dua puluh per delapan puluh", "tensi 120/80"),
        ("sudah tiga hari lalu", "sudah 3 hari lalu"),
        ("dua koma lima miligram", "2,5 mg"),
    ],
)
def test_normalize_spoken(spoken: str, expected: str) -> None:
    assert normalize_spoken(spoken) == expected


@pytest.mark.parametrize(
    ("spoken", "expected"),
    [
        # Salah dengar terdokumentasi (PROGRESS: "HbA1c 8,2 persen" ditulis "person").
        ("HbA1c delapan koma dua person.", "HbA1c 8,2%."),
        ("Saturasinya 97 person", "Saturasinya 97%"),
        # Satuan yang dieja terpisah atau dibaca per huruf.
        ("amlodipin lima mili gram", "amlodipin 5 mg"),
        ("parasetamol lima ratus em ge", "parasetamol 500 mg"),
        ("gula darah seratus mili gram per desiliter", "gula darah 100 mg/dL"),
        ("infus lima ratus mili liter", "infus 500 ml"),
        ("vitamin B12 lima ratus mikro gram", "vitamin B12 500 mcg"),
    ],
)
def test_normalize_misheard_units(spoken: str, expected: str) -> None:
    assert normalize_spoken(spoken) == expected


@pytest.mark.parametrize(
    "text",
    [
        # Tanpa bilangan di depannya, kata tetap utuh.
        "person in charge poli",
        "em ge apa itu, dok?",
        "mili gram atau gram?",
        # Negasi dan sisi tubuh tidak tersentuh.
        "tidak ada demam, kaki kiri bengkak, tangan kanan nggak kesemutan",
    ],
)
def test_misheard_units_need_number_context(text: str) -> None:
    assert normalize_spoken(text) == text


WORDS = st.sampled_from(
    "nol satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas seratus "
    "seribu belas puluh ratus ribu koma per persen miligram derajat celsius suhu salah "
    "sama lain tensi kali sehari 5 38,5 158/90 mg - . , satu-satunya".split()
)


@given(st.lists(WORDS, max_size=14))
def test_normalize_spoken_idempotent(words: list[str]) -> None:
    text = " ".join(words)
    once = normalize_spoken(text)
    assert normalize_spoken(once) == once


@given(st.text(alphabet="abcekmrst ,.-", max_size=40))
def test_non_numbers_unchanged(text: str) -> None:
    assert normalize_spoken(text) == text
