"""Kamus lokal MedVoice: obat, singkatan, istilah awam, dan istilah klinis.

Berkas data berada di `app/lexicon/` dan ditinjau sebagai data. Kunci berawalan `_` adalah
metadata (sumber, keterangan) dan diabaikan oleh pemuat.
"""

import json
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
