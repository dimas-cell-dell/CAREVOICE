"""Normalisasi bilangan bahasa Indonesia yang diucapkan menjadi digit.

Fungsi bersifat idempoten dan hanya mengubah frasa bilangan, satuan yang langsung mengikuti
bilangan, serta pasangan tekanan darah. Kata berpenghubung seperti "satu-satunya" tidak berubah.
"""

import re

DIGITS = {
    "nol": 0,
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
}
MULTIPLIERS = {"belas", "puluh", "ratus"}
WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
SPACE = re.compile(r"\s+")
NUMBER = r"\d+(?:,\d+)?"
# Salah dengar satuan yang terdokumentasi di docs/PROGRESS.md. Hanya berlaku bila satuan langsung
# mengikuti bilangan, jadi kata yang sama di luar konteks angka tidak berubah.
SPELLING = (
    (re.compile(rf"({NUMBER})\s*person\b", re.I), r"\1 persen"),
    (re.compile(rf"({NUMBER})\s*mili\s+(gram|liter|meter)\b", re.I), r"\1 mili\2"),
    (re.compile(rf"({NUMBER})\s*mikro\s+gram\b", re.I), r"\1 mikrogram"),
    (re.compile(rf"({NUMBER})\s*em\s?ge\b", re.I), r"\1 miligram"),
)
UNITS = (
    (re.compile(rf"({NUMBER})\s*milimeter air raksa\b", re.I), r"\1 mmHg"),
    (re.compile(rf"({NUMBER})\s*derajat celsius\b", re.I), r"\1 °C"),
    (re.compile(rf"({NUMBER})\s*(?:miligram|mg) per desiliter\b", re.I), r"\1 mg/dL"),
    (re.compile(rf"({NUMBER})\s*(?:gram|g) per desiliter\b", re.I), r"\1 g/dL"),
    (re.compile(rf"({NUMBER})\s*miligram\b", re.I), r"\1 mg"),
    (re.compile(rf"({NUMBER})\s*mikrogram\b", re.I), r"\1 mcg"),
    (re.compile(rf"({NUMBER})\s*mililiter\b", re.I), r"\1 ml"),
    (re.compile(rf"({NUMBER})\s*kilogram\b", re.I), r"\1 kg"),
    (re.compile(rf"({NUMBER})\s*sentimeter\b", re.I), r"\1 cm"),
    (re.compile(rf"({NUMBER})\s*persen\b", re.I), r"\1%"),
)
DEGREE = re.compile(rf"({NUMBER})\s*derajat\b(?!\s*celsius)", re.I)
TEMPERATURE_CONTEXT = re.compile(r"\b(?:suhu|demam|panas|termometer)\w*", re.I)
PRESSURE = re.compile(r"(?<![\d,/])(\d{2,3})\s+per\s+(\d{2,3})(?!\d|,\d|/)", re.I)
HBA1C = re.compile(r"\b(Hb)?A satu C\b", re.I)


def _digit(word: str, following: str) -> int | None:
    value = DIGITS.get(word)
    return value if value is not None and following not in MULTIPLIERS else None


def _below_thousand(words: list[str], start: int) -> tuple[int, int] | None:
    position = start
    total = 0
    found = False

    def at(index: int) -> str:
        return words[index] if index < len(words) else ""

    if at(position) == "seratus":
        total, position, found = 100, position + 1, True
    elif DIGITS.get(at(position), 0) > 0 and at(position + 1) == "ratus":
        total, position, found = DIGITS[at(position)] * 100, position + 2, True
    word, following = at(position), at(position + 1)
    if word == "sepuluh":
        return total + 10, position + 1
    if word == "sebelas":
        return total + 11, position + 1
    if DIGITS.get(word, 0) > 0 and following == "belas":
        return total + 10 + DIGITS[word], position + 2
    if DIGITS.get(word, 0) > 0 and following == "puluh":
        total, position = total + DIGITS[word] * 10, position + 2
        unit = _digit(at(position), at(position + 1))
        if unit:
            total, position = total + unit, position + 1
        return total, position
    unit = _digit(word, following)
    if unit is not None and (unit > 0 or not found):
        return total + unit, position + 1
    return (total, position) if found else None


def _number(words: list[str], start: int) -> tuple[int, int] | None:
    if words[start] == "seribu":
        thousands, position = 1, start + 1
    else:
        head = _below_thousand(words, start)
        if head is None:
            return None
        value, position = head
        if position >= len(words) or words[position] != "ribu" or value == 0:
            return value, position
        thousands, position = value, position + 1
    tail = _below_thousand(words, position) if position < len(words) else None
    if tail is None:
        return thousands * 1000, position
    return thousands * 1000 + tail[0], tail[1]


def _protected(words: list[str], index: int) -> int:
    # Jumlah kata idiomatis yang dilewati tanpa diubah.
    if words[index] != "satu":
        return 0
    if index and words[index - 1] == "salah":
        return 1
    if words[index + 1 : index + 3] == ["per", "satu"]:
        return 3
    if words[index + 1 : index + 3] == ["sama", "lain"]:
        return 1
    return 0


def _convert_words(text: str) -> str:
    tokens = list(WORD.finditer(text))
    output: list[str] = []
    cursor = 0
    index = 0
    while index < len(tokens):
        # Rangkaian kata yang hanya dipisah spasi dapat membentuk satu frasa bilangan.
        run = [index]
        while run[-1] + 1 < len(tokens) and SPACE.fullmatch(
            text[tokens[run[-1]].end() : tokens[run[-1] + 1].start()]
        ):
            run.append(run[-1] + 1)
        words = [tokens[i].group().casefold() for i in run]
        local = 0
        while local < len(words):
            skip = _protected(words, local)
            if skip:
                local += skip
                continue
            parsed = _number(words, local)
            if parsed is None:
                local += 1
                continue
            value, end = parsed
            rendered = str(value)
            if end + 1 < len(words) and words[end] == "koma":
                decimals = ""
                position = end + 1
                while (
                    position < len(words)
                    and _digit(
                        words[position], words[position + 1] if position + 1 < len(words) else ""
                    )
                    is not None
                ):
                    decimals += str(DIGITS[words[position]])
                    position += 1
                if decimals:
                    rendered, end = f"{rendered},{decimals}", position
            first, last = tokens[run[local]], tokens[run[end - 1]]
            output.append(text[cursor : first.start()])
            output.append(rendered)
            cursor = last.end()
            local = end
        index = run[-1] + 1
    output.append(text[cursor:])
    return "".join(output)


def normalize_spoken(text: str) -> str:
    text = HBA1C.sub(lambda match: f"{match[1] or ''}A1c", text)
    text = _convert_words(text)
    for pattern, replacement in (*SPELLING, *UNITS):
        text = pattern.sub(replacement, text)
    if TEMPERATURE_CONTEXT.search(text):
        text = DEGREE.sub(r"\1 °C", text)

    def pressure(match: re.Match[str]) -> str:
        high, low = int(match[1]), int(match[2])
        return f"{high}/{low}" if 40 <= high <= 320 and 20 <= low <= high else match[0]

    return PRESSURE.sub(pressure, text)
