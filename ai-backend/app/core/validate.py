import re
from bisect import bisect_right
from collections.abc import Iterable
from typing import Literal

from pydantic import Field
from rapidfuzz.fuzz import partial_ratio_alignment

from app.api.schemas import (
    AnalyzeSegment,
    ClinicalField,
    Contract,
    Item,
    ItemStatus,
    Missed,
    MissedKind,
)
from app.core import lexicon
from app.core.numbers import normalize_spoken

TOKEN = re.compile(r"[^\W_]+")
NUMBER = re.compile(r"\d+(?:[.,/]\d+)*")
NEGATION = re.compile(
    r"\b(?:tidak\b(?!\s+(?:terkontrol|terkendali|teratur|mencapai|nyaman|enak))|tanpa|"
    r"belum (?:ada|minum|pernah)|menyangkal|disangkal|bukan)\b",
    re.I,
)
UNCERTAIN = re.compile(r"\b(?:dugaan|diduga|kemungkinan|mungkin|curiga|suspek|mengarah ke)\b", re.I)
PLANNED = re.compile(
    r"\b(?:akan|nanti|kita cek|saya minta|rujuk|ulang|dijadwalkan|rencana\w*|direncanakan|"
    r"dipertimbangkan|mempertimbangkan)\b",
    re.I,
)
# Istilah tanda vital; `tanda_vital` tanpa istilah ini atau tanpa angka bukan pengukuran vital.
VITAL_TERMS = re.compile(
    r"\b(?:tensi\w*|tekanan darah|td|nadi\w*|suhu\w*|berat\w*|tinggi\w*|saturasi|spo2|"
    r"napas|respirasi|bb|tb|mmhg|kg|cm)\b|°c",
    re.I,
)
LAB_UNITS = re.compile(r"\d\s*(?:mg/dl|g/dl|mmol/l|u/l|iu/l)\b", re.I)
HISTORY_MARKERS = re.compile(
    r"\b(?:pernah|riwayat|didiagnosis|diagnosis|diagnosanya|operasi|dirawat|menjalani|"
    r"transfusi|cuci darah)\b",
    re.I,
)
ALLERGY_MARKERS = re.compile(
    r"\b(?:alergi\w*|reaksi|gatal\w*|bentol|ruam|biduran|urtikaria)\b", re.I
)
LAB_TERMS = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(term)
        for term, kind in sorted(lexicon.load("istilah_klinis").items(), key=lambda p: -len(p[0]))
        if kind == "penunjang"
    )
    + r"|a1c)\b",
    re.I,
)
BP = re.compile(r"\b(\d{2,3})\s*(?:/|per)\s*(\d{2,3})\b", re.I)
VITAL = re.compile(r"\b(suhu|nadi)\s*(?:tubuh\s*)?(\d+(?:[.,]\d+)?)", re.I)
UNITS = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mg|miligram|mcg|mikrogram|ml|mili|mililiter|"
    r"mmhg|kg|kilo|persen|x/menit|kali per menit|tablet|iu|°c)\b|\d+(?:[.,]\d+)?\s*%",
    re.I,
)
DRUGS = re.compile(
    r"\b(?:" + "|".join(re.escape(name) for name in lexicon.ALL_DRUG_NAMES) + r")\b", re.I
)
VOCAB = re.compile(
    r"\b(?:"
    + "|".join(re.escape(term) for term in sorted(lexicon.CLINICAL_TERMS, key=len, reverse=True))
    + r")\b",
    re.I,
)
SYNONYMS = {
    "miligram": "mg",
    "mikrogram": "mcg",
    "mililiter": "ml",
    "mili": "ml",
    "kilo": "kg",
    "persen": "%",
    **{name: generic for name, generic in lexicon.DRUG_VARIANTS.items() if " " not in name},
    **{name: generic for name, generic in lexicon.BRAND_TO_GENERIC.items() if " " not in generic},
}
WORD_NUMBERS = {"satu": "1", "dua": "2", "tiga": "3", "empat": "4", "lima": "5"}
COMMON = set(
    "pasien dokter melaporkan dilaporkan menyebutkan mengatakan keluhan mengeluh merasa "
    "terdapat ditemukan tercatat hasil untuk yang pada di ke dari selama dalam mulai sejak "
    "dengan dan atau ada tidak tanpa menyangkal disangkal diagnosis dugaan diduga waktu "
    "adalah pernah kondisi masih akan ini itu per dilakukan direncanakan dok".split()
)
ALIASES = (
    SYNONYMS
    | WORD_NUMBERS
    | {
        "tensinya": "tensi",
        "td": "tensi",
        "tekanannya": "tensi",
        "suhunya": "suhu",
        "nadinya": "nadi",
    }
)
PATTERNS: tuple[tuple[MissedKind, re.Pattern[str]], ...] = (
    ("obat", DRUGS),
    ("angka_satuan", BP),
    ("angka_satuan", UNITS),
    ("istilah_vocab", VOCAB),
)
UNSUPPORTED_FACTS = {
    "bukti_hanya_pertanyaan",
    "dosis_tidak_didukung",
    "negasi_tidak_didukung",
    "angka_tidak_didukung",
    "nama_obat_tidak_didukung",
    "teks_tidak_didukung",
    "nilai_dikoreksi",
}
# Penanda koreksi oleh pembicara: nilai sesudah penanda menggantikan nilai sebelumnya.
CORRECTION_FORWARD = re.compile(r"\b(?:eh|maksud saya|maksudnya|ralat|koreksi|salah sebut)\b", re.I)
# "X, bukan Y": nilai sesudah "bukan" adalah nilai yang dibantah.
CORRECTION_DENIED = re.compile(r"\bbukan\b([^.;!?]*)", re.I)


class ClinicalStatement(Contract):
    field: ClinicalField
    status: ItemStatus
    teks: str = Field(min_length=1, max_length=700)
    nama: str = Field(default="", max_length=200)
    dosis: str = Field(default="", max_length=200)


class ExtractedItem(ClinicalStatement):
    evidence: str = Field(min_length=1, max_length=1600)
    segment_idxs: list[int] = Field(min_length=1, max_length=8)


def normalize(text: str) -> str:
    return " ".join(token.group().casefold() for token in TOKEN.finditer(text))


def normalize_dose(text: str) -> str:
    def substitute(match: re.Match[str]) -> str:
        return SYNONYMS.get(match[0].casefold(), match[0])

    text = re.sub(r"\b(?:miligram|mikrogram|mililiter|mili)\b", substitute, text, flags=re.I)
    text = re.sub(r"\bper\s+(\d+)\s+jam\b", r"setiap \1 jam", text, flags=re.I)
    text = re.sub(r"\bsekali sehari\b", "1x/hari", text, flags=re.I)
    text = re.sub(r"\b(\d+)\s*x\s*1\b", r"\1x/hari", text, flags=re.I)
    return re.sub(
        r"\b(satu|dua|tiga|empat|lima|\d+)\s+kali sehari\b",
        lambda match: WORD_NUMBERS.get(match[1].casefold(), match[1]) + "x/hari",
        text.strip(),
        flags=re.I,
    )


def matched_quote(source: str, evidence: str) -> str:
    tokens = list(TOKEN.finditer(source))
    words = [token.group().casefold() for token in tokens]
    haystack = " ".join(words)
    needle = normalize(evidence)
    if not needle or not haystack:
        return ""
    exact = haystack.find(needle)
    if (
        exact >= 0
        and not (exact and haystack[exact - 1] != " ")
        and (exact + len(needle) == len(haystack) or haystack[exact + len(needle)] == " ")
    ):
        left, right = exact, exact + len(needle)
    else:
        alignment = partial_ratio_alignment(needle, haystack, score_cutoff=90)
        if alignment is None or len(needle) < 12:
            return ""
        if alignment.dest_end - alignment.dest_start < len(needle) * 0.9:
            return ""
        left, right = alignment.dest_start, alignment.dest_end
    starts = [0]
    for word in words[:-1]:
        starts.append(starts[-1] + len(word) + 1)
    start = tokens[bisect_right(starts, left) - 1].start()
    end = tokens[bisect_right(starts, right - 1) - 1].end()
    if trailing_question := re.match(r"^[^.!?]*\?", source[end:]):
        end += trailing_question.end()
    elif trailing_percent := re.match(r"\s*%", source[end:]):
        end += trailing_percent.end()
    return source[start:end]


def numbers(text: str) -> set[str]:
    normalized = normalize_spoken(text).casefold()
    normalized = re.sub(r"\b(\d+)\s+per\s+(\d+)\b", r"\1/\2", normalized)
    values = {match.group().replace(",", ".") for match in NUMBER.finditer(normalized)}
    return values | {part for value in values if "/" in value for part in value.split("/")}


def corrected_values(evidence: str) -> tuple[set[str], set[str]]:
    # Mengembalikan (nilai yang dikoreksi, nilai akhir) dari bukti yang memuat koreksi.
    text = normalize_dose(evidence)
    stale: set[str] = set()
    fresh: set[str] = set()
    marker = CORRECTION_FORWARD.search(text)
    if marker is not None:
        before, after = numbers(text[: marker.start()]), numbers(text[marker.end() :])
        if after:
            stale |= before - after
            fresh |= after
    for denial in CORRECTION_DENIED.finditer(text):
        before, after = numbers(text[: denial.start()]), numbers(denial[1])
        if before and after:
            stale |= after - before
            fresh |= before
    return stale, fresh


def unusual_vital(text: str) -> bool:
    for reading in BP.finditer(text):
        systolic, diastolic = int(reading[1]), int(reading[2])
        if not (20 <= diastolic <= systolic <= 320):
            return True
    for reading in VITAL.finditer(text):
        value = float(reading[2].replace(",", "."))
        if reading[1].casefold() == "suhu" and not (20 <= value <= 48):
            return True
        if reading[1].casefold() == "nadi" and not (10 <= value <= 350):
            return True
    return False


def stem(word: str) -> str:
    # Enklitik -nya/-ku tidak mengubah konsep klinis ("trombositnya" = "trombosit").
    # Dipakai simetris pada bukti dan pernyataan.
    if word in ALIASES:
        return ALIASES[word]
    if word.endswith("nya") and len(word) > 6:
        word = word[:-3]
    elif word.endswith("ku") and len(word) > 5:
        word = word[:-2]
    return ALIASES.get(word, word)


def facts(text: str) -> set[str]:
    text = re.sub(r"\btekanan darah\b", "tensi", text.casefold().replace("%", " persen"))
    return {
        stem(word)
        for word in normalize(text).split()
        if word not in COMMON and not word.isdecimal()
    }


def negates(evidence: str, statement: str) -> bool:
    focus = facts(statement)
    if not focus:
        return False
    previous = ""
    for clause in re.split(r"[.!?;]|\b(?:tetapi|namun)\b|\bdan (?=tidak\s)", evidence):
        match = NEGATION.search(clause)
        if match is not None:
            current = facts(clause)
            if focus & current or (not current - {"dok"} and focus & facts(previous)):
                return True
        previous = clause
    return False


def reclassify(field: ClinicalField, statement: str, speaker: str) -> ClinicalField:
    # `tanda_vital` hanya untuk pengukuran vital. Nilai laboratorium menjadi penunjang,
    # pernyataan tanpa angka menjadi keluhan atau pemeriksaan sesuai penutur.
    vital = VITAL_TERMS.search(statement) or BP.search(statement)
    lab = LAB_TERMS.search(statement) or LAB_UNITS.search(statement)
    if field == "pemeriksaan_fisik" and re.search(r"\d", statement):
        if lab and not vital:
            return "penunjang"
        if vital:
            return "tanda_vital"
    if field != "tanda_vital":
        return field
    if lab and not vital:
        return "penunjang"
    if not re.search(r"\d", statement):
        return "pemeriksaan_fisik" if speaker == "dokter" else "keluhan_lain"
    if not vital:
        return "pemeriksaan_fisik"
    return field


def negated_field(field: ClinicalField, statement: str) -> ClinicalField:
    # Penyangkalan bukan keluhan utama. Riwayat yang disangkal butuh penanda riwayat;
    # tanpa itu butir adalah gejala yang disangkal. Alergi butuh penanda alergi atau obat.
    history = HISTORY_MARKERS.search(statement)
    if field == "keluhan_utama":
        return "riwayat" if history else "keluhan_lain"
    if field == "riwayat" and not history:
        return "keluhan_lain"
    if field == "alergi" and not (ALLERGY_MARKERS.search(statement) or DRUGS.search(statement)):
        return "keluhan_lain"
    return field


def validate(candidate: ExtractedItem, segments: dict[int, AnalyzeSegment]) -> Item:
    cited = [segments[idx] for idx in dict.fromkeys(candidate.segment_idxs) if idx in segments]
    original = " ".join(segment.text for segment in cited)
    evidence = matched_quote(original, candidate.evidence)
    reasons: list[str] = []
    verdict: Literal["diterima", "ditandai", "ditolak"] = "diterima"
    status = candidate.status
    name = candidate.nama.strip()
    if not evidence or len(cited) != len(set(candidate.segment_idxs)):
        verdict = "ditolak"
        reasons.append("bukti_tidak_ditemukan")
    else:
        if evidence.endswith("?"):
            reasons.append("bukti_hanya_pertanyaan")
        speaker = cited[-1].speaker
        field = reclassify(candidate.field, candidate.teks, speaker)
        if field != candidate.field:
            candidate = candidate.model_copy(update={"field": field})
        if status == "dinyatakan_dokter" and speaker != "dokter":
            status = "dilaporkan_pasien"
            reasons.append("pembicara_tidak_sesuai")
        elif status == "dilaporkan_pasien" and speaker == "dokter":
            # Status mengikuti segmen penutur; segmen dokter berisi pernyataan dokter.
            status = "dinyatakan_dokter"
        negated = negates(evidence, candidate.teks)
        asserts_negation = bool(NEGATION.search(candidate.teks))
        if status == "dinegasi" and not negated:
            status = "dinyatakan_dokter" if speaker == "dokter" else "dilaporkan_pasien"
            if not asserts_negation:
                reasons.append("status_negasi_dikoreksi")
        if asserts_negation and not negated:
            reasons.append("negasi_tidak_didukung")
        if negated and candidate.field in {
            "keluhan_utama",
            "keluhan_lain",
            "alergi",
            "diagnosis",
            "riwayat",
        }:
            status = "dinegasi"
            if not asserts_negation:
                reasons.append("negasi_tidak_didukung")
        if (
            candidate.field in {"penunjang", "tindakan"}
            and not negated
            and PLANNED.search(evidence)
        ) or (candidate.field == "rencana" and status != "dinegasi"):
            status = "direncanakan"
        if status == "dinegasi":
            field = negated_field(candidate.field, candidate.teks)
            if field != candidate.field:
                candidate = candidate.model_copy(update={"field": field})
        dosage = normalize_dose(candidate.dosis)
        asserted_numbers = numbers(normalize_dose(candidate.teks) + " " + dosage)
        unsupported_numbers = asserted_numbers - numbers(normalize_dose(evidence))
        stale, fresh = corrected_values(evidence)
        if asserted_numbers & stale and not asserted_numbers & fresh:
            reasons.append("nilai_dikoreksi")
        if unsupported_numbers or (
            candidate.field == "tanda_vital"
            and set(BP.findall(candidate.teks)) - set(BP.findall(evidence))
        ):
            reasons.append("angka_tidak_didukung")
        if candidate.field == "obat":
            supported = facts(normalize_dose(evidence))
            asserted = facts(normalize_dose(candidate.teks))
        else:
            supported = facts(evidence)
            asserted = facts(candidate.teks)
        if BP.search(evidence) and "tensi" in supported:
            supported.add("mmhg")
        if asserted - supported:
            reasons.append("teks_tidak_didukung")
        if candidate.field == "tanda_vital" and unusual_vital(candidate.teks):
            reasons.append("tanda_vital_di_luar_batas")
        if candidate.field == "obat":
            drugs = {match[0].casefold() for match in DRUGS.finditer(candidate.teks)}
            supported_drugs = {match[0].casefold() for match in DRUGS.finditer(evidence)}
            provided_drugs = {match[0].casefold() for match in DRUGS.finditer(name)}
            if (
                len(drugs) == 1
                and drugs <= supported_drugs
                and (not name or provided_drugs == drugs)
            ):
                name = next(iter(drugs))
            if (
                not name
                or len(drugs) > 1
                or f" {normalize(name)} " not in f" {normalize(evidence)} "
            ):
                reasons.append("nama_obat_tidak_didukung")
            elif not DRUGS.fullmatch(normalize(name)):
                reasons.append("obat_belum_dikenal")
            if set(normalize(dosage).split()) - set(normalize(normalize_dose(evidence)).split()):
                reasons.append("dosis_tidak_didukung")
        if reasons:
            verdict = "ditandai"
    return Item(
        field=candidate.field,
        status=status,
        teks=candidate.teks.strip(),
        nama=name if candidate.field == "obat" else "",
        dosis=normalize_dose(candidate.dosis) if candidate.field == "obat" else "",
        evidence=evidence,
        segment_idxs=[segment.idx for segment in cited],
        start_ms=min((segment.start_ms for segment in cited), default=0),
        end_ms=max((segment.end_ms for segment in cited), default=0),
        verdict=verdict,
        reasons=reasons,
    )


def mention_key(text: str) -> str:
    pressure = re.sub(r"(?<=\d)\s+per\s+(?=\d)", "/", text)
    return f" {normalize(normalize_dose(pressure).replace('%', ' persen'))} "


def omissions(items: Iterable[Item], segments: list[AnalyzeSegment]) -> list[Missed]:
    covered: dict[int, list[tuple[str, str]]] = {}
    for item in items:
        if item.verdict != "ditolak" and not UNSUPPORTED_FACTS.intersection(item.reasons):
            contents = mention_key(f"{item.teks} {item.nama} {item.dosis}")
            for idx in item.segment_idxs:
                covered.setdefault(idx, []).append((mention_key(item.evidence), contents))
    missed: list[Missed] = []
    for segment in segments:
        spans: list[tuple[int, int]] = []
        for kind, pattern in PATTERNS:
            for match in pattern.finditer(segment.text):
                mention = match[0]
                if any(begin <= match.start() < end for begin, end in spans):
                    continue
                spans.append(match.span())
                key = mention_key(mention)
                if not any(
                    key in evidence and key in contents
                    for evidence, contents in covered.get(segment.idx, [])
                ):
                    missed.append(
                        Missed(
                            kind=kind,
                            mention=mention,
                            segment_idx=segment.idx,
                            start_ms=segment.start_ms,
                            end_ms=segment.end_ms,
                        )
                    )
    return missed
