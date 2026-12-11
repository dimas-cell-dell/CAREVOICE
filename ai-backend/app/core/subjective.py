"""Penyusun Subjektif (S) per periode waktu (Revisi C), mode deterministik.

Bentuk mengikuti referensi: blok per periode dari yang terlama sampai hari masuk, kalimat naratif
orang ketiga, penanda (+) untuk yang ada dan (-) untuk yang disangkal. Tidak ada LLM di sini:
waktu diurai dengan aturan dari kutipan bukti, polaritas diturunkan dari `status` butir, dan teks
kalimat hanya menyusun ulang teks butir yang sudah lolos validator ditambah kata templat tetap
("Pasien", "mengeluhkan", "Riwayat"). Karena itu ringkasan tidak dapat memuat angka, obat, atau
negasi yang tidak ada di butir sumber.
"""

import re
from dataclasses import dataclass

from app.api.schemas import Item, SOAPSentence
from app.core.validate import UNSUPPORTED_FACTS

DEFAULT_ANCHOR = "Masuk Rumah Sakit"
S_FIELDS = {"keluhan_utama", "keluhan_lain", "riwayat", "alergi"}
UNIT_DAYS = {"jam": 0, "hari": 1, "minggu": 7, "pekan": 7, "bulan": 30, "tahun": 365}
UNIT_LABEL = {
    "hari": "Hari",
    "minggu": "Minggu",
    "pekan": "Minggu",
    "bulan": "Bulan",
    "tahun": "Tahun",
}
UNITS = r"(jam|hari|minggu|pekan|bulan|tahun)"
AMOUNT = r"(\d+|se)"
HEDGE = r"(?:kurang lebih\s+|sekitar\s+|kira-kira\s+|kurleb\s+)?"
# "sejak 3 hari", "sudah seminggu", "selama 2 bulan": butuh kata penghubung waktu agar "3 kali
# sehari" atau "umur 5 tahun" tidak dibaca sebagai onset.
SINCE = re.compile(rf"\b(?:sejak|sudah|udah|dari|selama)\s+{HEDGE}{AMOUNT}\s*{UNITS}\b", re.I)
# "3 hari lalu", "seminggu yang lalu", "2 jam sebelum", "sebulan terakhir", "5 tahun ini".
AGO = re.compile(
    rf"\b{AMOUNT}\s*{UNITS}\s+(?:yang\s+)?(?:lalu|sebelum\w*|terakhir|belakangan|ini)\b", re.I
)
RELATIVE = (
    (re.compile(r"\bkemarin lusa\b|\blusa kemarin\b", re.I), (2, "hari")),
    (re.compile(r"\bkemarin\b", re.I), (1, "hari")),
    (re.compile(r"\b(?:minggu|pekan) (?:lalu|kemarin)\b", re.I), (1, "minggu")),
    (re.compile(r"\bbulan (?:lalu|kemarin)\b", re.I), (1, "bulan")),
    (re.compile(r"\btahun (?:lalu|kemarin)\b", re.I), (1, "tahun")),
)
TODAY = re.compile(
    r"\b(?:hari ini|tadi(?: pagi| siang| sore| malam)?|barusan|pagi ini|siang ini|sore ini|"
    r"malam ini|sejak pagi)\b",
    re.I,
)
NEGATION_PREFIX = re.compile(
    r"^(?:(?:tidak|nggak|enggak|ngga|gak|tak|belum)\s+(?:ada\s+|pernah\s+|punya\s+)?|"
    r"tanpa\s+|menyangkal\s+|bukan\s+)",
    re.I,
)
NEGATION_WORD = re.compile(r"\b(?:tidak|nggak|enggak|ngga|gak|tak|belum|tanpa|bukan)\b", re.I)
NEGATION_SUFFIX = re.compile(r"\s+(?:disangkal|tidak ada|negatif)$", re.I)
COMPLAINT_PREFIX = re.compile(
    r"^(?:pasien\s+|saya\s+)?(?:mengeluhkan|mengeluh|merasakan|merasa|keluhan)\s+", re.I
)
VERB_PREFIX = re.compile(
    r"^(?:minum|mengonsumsi|memakai|pakai|diberi|rutin|tidak rutin|kadang|jarang)\b", re.I
)


@dataclass(frozen=True)
class Period:
    """Satu periode. `value` 0 berarti hari masuk (termasuk "N jam sebelum masuk")."""

    value: int
    unit: str

    @property
    def days(self) -> int:
        return self.value * UNIT_DAYS.get(self.unit, 0)

    @property
    def admission(self) -> bool:
        return self.days == 0

    def label(self, anchor: str) -> str:
        if self.admission:
            return f"Hari {anchor}"
        return f"{self.value} {UNIT_LABEL[self.unit]} Sebelum {anchor}"


ADMISSION = Period(0, "")


def _period(value: str, unit: str) -> Period:
    unit = unit.casefold()
    amount = 1 if value.casefold() == "se" else int(value)
    if unit == "jam" or amount == 0:
        return ADMISSION
    return Period(amount, "minggu" if unit == "pekan" else unit)


def parse_period(text: str) -> Period | None:
    """Periode yang disebut eksplisit di teks, atau None bila tidak ada keterangan waktu."""
    found: list[tuple[int, Period]] = []
    for pattern in (SINCE, AGO):
        found += [(match.start(), _period(match[1], match[2])) for match in pattern.finditer(text)]
    for pattern, (value, unit) in RELATIVE:
        found += [(match.start(), Period(value, unit)) for match in pattern.finditer(text)]
    if found:
        # Keterangan pertama di kalimat menyatakan onset fakta itu.
        return min(found, key=lambda pair: pair[0])[1]
    if TODAY.search(text):
        return ADMISSION
    return None


def item_period(item: Item) -> Period | None:
    return parse_period(item.teks) or parse_period(item.evidence)


def phrase(text: str) -> str:
    text = " ".join(text.split()).rstrip(" .,;:!?")
    first = text.split(" ", 1)[0]
    # Huruf kecil di awal kecuali singkatan atau nama ("BAB", "HbA1c", "Amlodipine").
    if first[:1].isupper() and first[1:].islower():
        text = text[:1].lower() + text[1:]
    return text


def sentence_case(text: str) -> str:
    return text[:1].upper() + text[1:]


def negative_phrase(item: Item) -> str:
    text = phrase(item.teks)
    stripped = NEGATION_SUFFIX.sub("", NEGATION_PREFIX.sub("", text))
    return stripped or text


def label_phrase(item: Item, negative: bool) -> str:
    return negative_phrase(item) if negative else COMPLAINT_PREFIX.sub("", phrase(item.teks))


def has_negation(text: str) -> bool:
    return bool(NEGATION_PREFIX.match(phrase(text)) or NEGATION_SUFFIX.search(phrase(text)))


def included(item: Item) -> bool:
    if item.verdict == "ditolak" or set(item.reasons) & UNSUPPORTED_FACTS or not item.teks.strip():
        return False
    if item.status == "direncanakan":
        return False
    # Obat yang dilaporkan pasien adalah riwayat pengobatan; obat dari dokter tetap di P.
    return item.field in S_FIELDS or (item.field == "obat" and item.status == "dilaporkan_pasien")


@dataclass
class Draft:
    rank: int
    text: str
    indexes: list[int]
    flagged: bool


def _positive(item: Item, index: int, admission: bool, first_complaint: bool) -> Draft | None:
    text = phrase(item.teks)
    if has_negation(item.teks):
        # Status bukan "dinegasi" tetapi teks berbentuk negasi: tulis apa adanya tanpa penanda
        # agar "(+)" tidak pernah menempel pada frasa negatif ("tidak membaik (+)").
        return Draft(4, f"{sentence_case(text)}.", [index], item.verdict == "ditandai")
    flagged = item.verdict == "ditandai"
    if item.field == "obat":
        body = text if VERB_PREFIX.match(text) else f"mengonsumsi {text}"
        return Draft(0, f"Pasien {body}.", [index], flagged)
    if item.field == "riwayat":
        if re.match(r"^(?:riwayat|pernah|didiagnosis)\b", text, re.I):
            prefix = "Riwayat" if text.casefold().startswith("riwayat") else "Pasien"
            body = text[len("riwayat") :].strip() if prefix == "Riwayat" else text
            return Draft(0, f"{prefix} {body} (+).", [index], flagged)
        return Draft(0, f"Riwayat {text} (+).", [index], flagged)
    if item.field == "alergi":
        body = text if text.casefold().startswith("alergi") else f"alergi {text}"
        return Draft(1, f"Riwayat {body} (+).", [index], flagged)
    if item.field == "keluhan_utama":
        body = COMPLAINT_PREFIX.sub("", text)
        lead = (
            "Pasien datang dengan keluhan"
            if admission and first_complaint
            else "Pasien mengeluhkan"
        )
        return Draft(2, f"{lead} {body} (+).", [index], flagged)
    return None  # keluhan_lain positif digabung per blok


def compose_block(rows: list[tuple[int, Item]], admission: bool) -> list[Draft]:
    drafts: list[Draft] = []
    accompanying: list[tuple[int, Item]] = []
    negatives: list[tuple[int, Item]] = []
    first_complaint = True
    for index, item in rows:
        if item.status == "dinegasi":
            if NEGATION_WORD.search(negative_phrase(item)):
                # Negasi di tengah frasa ("dada tidak nyeri"): "(-)" akan menjadi negasi ganda.
                # Tulis apa adanya tanpa penanda.
                drafts.append(
                    Draft(
                        4,
                        f"{sentence_case(phrase(item.teks))}.",
                        [index],
                        item.verdict == "ditandai",
                    )
                )
            else:
                negatives.append((index, item))
            continue
        if item.field == "keluhan_lain" and not has_negation(item.teks):
            accompanying.append((index, item))
            continue
        draft = _positive(item, index, admission, first_complaint)
        if draft is not None:
            first_complaint = first_complaint and item.field != "keluhan_utama"
            drafts.append(draft)
    for rank, group, marker in ((3, accompanying, "(+)"), (5, negatives, "(-)")):
        if not group:
            continue
        parts = [f"{label_phrase(item, marker == '(-)')} {marker}" for _, item in group]
        drafts.append(
            Draft(
                rank,
                sentence_case(", ".join(parts)) + ".",
                [index for index, _ in group],
                any(item.verdict == "ditandai" for _, item in group),
            )
        )
    # Urutan: riwayat/obat, alergi, keluhan utama, penyerta (+), lain-lain, negatif pertinent (-).
    return sorted(drafts, key=lambda draft: draft.rank)


def compose_subjective(items: list[Item], anchor: str = DEFAULT_ANCHOR) -> list[SOAPSentence]:
    """Kalimat S berkelompok per periode; kosong bila tidak ada butir S."""
    chosen = sorted(
        ((index, item) for index, item in enumerate(items) if included(item)),
        key=lambda pair: (pair[1].start_ms, pair[0]),
    )
    blocks: dict[Period, list[tuple[int, Item]]] = {}
    current: Period | None = None
    for index, item in chosen:
        # Butir tanpa keterangan waktu mengikuti periode yang sedang dibicarakan (konteks
        # percakapan); sebelum ada keterangan waktu sama sekali, masuk hari masuk.
        period = item_period(item)
        if period is not None:
            current = period
        blocks.setdefault(period or current or ADMISSION, []).append((index, item))
    ordered = sorted(blocks, key=lambda period: (-period.days, period.unit))
    sentences: list[SOAPSentence] = []
    for order, period in enumerate(ordered):
        for draft in compose_block(blocks[period], period.admission):
            sentences.append(
                SOAPSentence(
                    section="S",
                    idx=len(sentences),
                    text=draft.text,
                    evidence_item_indexes=sorted(draft.indexes),
                    flagged=draft.flagged,
                    period_label=period.label(anchor),
                    period_order=min(order, 50),
                )
            )
    return sentences
