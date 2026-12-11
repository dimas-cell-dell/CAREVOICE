"""Kamus lokal MedVoice: obat, singkatan, istilah awam, dan istilah klinis.

Berkas data berada di `app/lexicon/` dan ditinjau sebagai data. Kunci berawalan `_` adalah
metadata (sumber, keterangan) dan diabaikan oleh pemuat.
"""

import json
import re
from pathlib import Path
from typing import Any

FOLDER = Path(__file__).resolve().parents[1] / "lexicon"


def load(name: str) -> dict[str, Any]:
    payload = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"Kamus {name} harus berupa objek")
    return {key.casefold(): value for key, value in payload.items() if not key.startswith("_")}


_generic = load("obat_generik")
GENERIC_DRUGS: tuple[str, ...] = tuple(_generic)
DRUG_VARIANTS: dict[str, str] = {
    variant.casefold(): generic for generic, variants in _generic.items() for variant in variants
}
BRAND_TO_GENERIC: dict[str, str] = {
    brand: str(generic).casefold() for brand, generic in load("obat_merek_generik").items()
}
LAY_TO_MEDICAL: dict[str, str] = {key: str(value) for key, value in load("awam_medis").items()}
ABBREVIATIONS: dict[str, str] = {key: str(value) for key, value in load("singkatan").items()}
CLINICAL_TERMS: tuple[str, ...] = tuple(load("istilah_klinis"))
MIXED_TERMS: dict[str, str] = {key: str(value) for key, value in load("istilah_campuran").items()}
WHISPER_TERMS: tuple[str, ...] = tuple(
    json.loads((FOLDER / "whisper_hotwords.json").read_text(encoding="utf-8-sig"))["istilah"]
)
ALL_DRUG_NAMES: tuple[str, ...] = tuple(
    sorted({*GENERIC_DRUGS, *DRUG_VARIANTS, *BRAND_TO_GENERIC}, key=len, reverse=True)
)
_prompt_v2 = load("whisper_prompt_v2")
WHISPER_PROMPT_V2: str = str(_prompt_v2["kalimat_awal"])
WHISPER_EXTRA_TERMS: tuple[str, ...] = tuple(str(term) for term in _prompt_v2["istilah_tambahan"])
MISHEARD: dict[str, str] = {key: str(value) for key, value in load("koreksi_dengar").items()}
# Hanya kata utuh: batas kiri/kanan bukan huruf, angka, atau tanda hubung.
_MISHEARD = re.compile(
    r"(?<![\w-])(" + "|".join(re.escape(key) for key in MISHEARD) + r")(?![\w-])", re.I
)


def correct_misheard(text: str) -> str:
    """Ganti salah dengar terdokumentasi dengan padanannya; huruf kapital awal dipertahankan.

    Sengaja tidak memakai jarak edit umum: tanpa daftar kata Indonesia yang lengkap, kata sah
    seperti "kiri"/"kini" atau "makan"/"makin" bisa ikut terkoreksi dan mengubah sisi tubuh atau
    makna klinis.
    """

    def replace(match: re.Match[str]) -> str:
        word = MISHEARD[match[1].casefold()]
        return word[:1].upper() + word[1:] if match[1][:1].isupper() else word

    return _MISHEARD.sub(replace, text) if MISHEARD else text
