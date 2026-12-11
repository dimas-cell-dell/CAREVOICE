"""Evaluasi komposer Subjektif per periode (Revisi C) pada set referensi fiktif.

Mengukur komposer saja: butir masukan mensimulasikan ekstraksi yang sudah lolos validator, jadi
skor tidak memuat galat STT atau LLM. Metrik: (a) akurasi periode per butir, (b) urutan kronologis
blok, (c) akurasi polaritas (+)/(-), (d) fakta halusinasi (angka, satuan, obat, istilah klinis di S
yang tidak ada di transkrip; target 0), (e) kelengkapan negatif pertinent, (f) kepatuhan format.

Contoh: uv run --locked python -m eval.run_subjective --split validation
"""

import argparse
import json
import re
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any

from app.api.schemas import Item, SOAPSentence
from app.core.subjective import COMPLAINT_PREFIX, compose_subjective, negative_phrase, phrase
from app.core.summary import unsupported

DATASET = Path(__file__).resolve().parent / "datasets" / "subjektif_referensi_fiktif.json"
LABEL = re.compile(
    r"^(?:Hari [A-Z][A-Za-z ]+|\d+ (?:Hari|Minggu|Bulan|Tahun) Sebelum [A-Z][A-Za-z ]+)$"
)
SEGMENT_MS = 5000


def build_items(case: dict[str, Any]) -> list[Item]:
    items = []
    for row in case["items"]:
        source = " ".join(case["segments"][index]["text"] for index in row["seg"])
        if row["evidence"] not in source:
            raise ValueError(f"{case['id']}: bukti tidak verbatim untuk '{row['teks']}'")
        start = row["seg"][0] * SEGMENT_MS
        items.append(
            Item(
                field=row["field"],
                status=row["status"],
                teks=row["teks"],
                evidence=row["evidence"],
                segment_idxs=row["seg"],
                start_ms=start,
                end_ms=row["seg"][-1] * SEGMENT_MS + SEGMENT_MS - 1,
                verdict="diterima",
            )
        )
    return items


def polarity(sentence: SOAPSentence, item: Item) -> str:
    candidates = [negative_phrase(item)] if item.status == "dinegasi" else []
    candidates += [COMPLAINT_PREFIX.sub("", phrase(item.teks)), phrase(item.teks)]
    lowered = sentence.text.casefold()
    for candidate in candidates:
        position = lowered.find(candidate.casefold())
        if position >= 0:
            tail = sentence.text[position + len(candidate) :]
            return "+" if tail.startswith(" (+)") else "-" if tail.startswith(" (-)") else ""
    return "?"


def score_case(case: dict[str, Any]) -> dict[str, Any]:
    items = build_items(case)
    rows = compose_subjective(items)
    owner = {index: row for row in rows for index in row.evidence_item_indexes}
    gold = case["items"]
    period_ok = polarity_ok = 0
    negatives = found_negatives = 0
    misses: list[dict[str, str]] = []
    for index, (row, expected) in enumerate(zip(items, gold, strict=True)):
        sentence = owner.get(index)
        got_period = sentence.period_label if sentence else "(hilang)"
        got_polarity = polarity(sentence, row) if sentence else "?"
        period_ok += got_period == expected["period"]
        polarity_ok += got_polarity == expected["polarity"]
        if expected["polarity"] == "-":
            negatives += 1
            found_negatives += got_polarity == "-"
        if got_period != expected["period"] or got_polarity != expected["polarity"]:
            misses.append(
                {
                    "teks": row.teks,
                    "periode_emas": expected["period"],
                    "periode": got_period,
                    "polaritas_emas": expected["polarity"],
                    "polaritas": got_polarity,
                }
            )
    labels = list(dict.fromkeys(row.period_label for row in rows))
    expected_order = case["periods"]
    pairs = [
        (left, right)
        for left, right in combinations(expected_order, 2)
        if left in labels and right in labels
    ]
    ordered_pairs = sum(labels.index(left) < labels.index(right) for left, right in pairs)
    transcript = " ".join(segment["text"] for segment in case["segments"])
    text = " ".join(row.text for row in rows)
    hallucinated = unsupported(text, transcript)
    plus_on_negation = [
        row.text
        for row in rows
        if re.search(r"\b(?:tidak|tanpa|belum|bukan|nggak)\b[^()]*\(\+\)", row.text, re.I)
    ]
    formatted = sum(
        bool(LABEL.match(row.period_label)) and row.text[:1].isupper() and row.text.endswith(".")
        for row in rows
    )
    return {
        "id": case["id"],
        "split": case["split"],
        "items": len(items),
        "periode_benar": period_ok,
        "polaritas_benar": polarity_ok,
        "negatif_emas": negatives,
        "negatif_ditemukan": found_negatives,
        "urutan_pasangan": len(pairs),
        "urutan_benar": ordered_pairs,
        "urutan_persis": labels == expected_order,
        "halusinasi": hallucinated,
        "plus_pada_negasi": len(plus_on_negation),
        "kalimat": len(rows),
        "format_patuh": formatted,
        "keluaran": [f"[{row.period_label}] {row.text}" for row in rows],
        "selisih": misses,
    }


def ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 3) if denominator else 1.0


def summarize(cases: list[dict[str, Any]]) -> dict[str, Any]:
    total = sum(case["items"] for case in cases)
    return {
        "kasus": len(cases),
        "butir": total,
        "akurasi_periode": ratio(sum(case["periode_benar"] for case in cases), total),
        "akurasi_urutan_pasangan": ratio(
            sum(case["urutan_benar"] for case in cases),
            sum(case["urutan_pasangan"] for case in cases),
        ),
        "urutan_persis": ratio(sum(case["urutan_persis"] for case in cases), len(cases)),
        "akurasi_polaritas": ratio(sum(case["polaritas_benar"] for case in cases), total),
        "halusinasi": sum(len(case["halusinasi"]) for case in cases)
        + sum(case["plus_pada_negasi"] for case in cases),
        "kelengkapan_negatif": ratio(
            sum(case["negatif_ditemukan"] for case in cases),
            sum(case["negatif_emas"] for case in cases),
        ),
        "kepatuhan_format": ratio(
            sum(case["format_patuh"] for case in cases), sum(case["kalimat"] for case in cases)
        ),
    }


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Evaluasi komposer Subjektif per periode",
        "",
        f"Tanggal {report['tanggal']}. Dataset `{report['dataset']}` (status "
        f"`{report['status']}`). Mode deterministik; butir masukan = ekstraksi emas, jadi galat "
        "STT/LLM tidak ikut diukur.",
        "",
        "| Split | Kasus | Butir | Periode | Urutan (pasangan) | Polaritas | Halusinasi "
        "| Negatif lengkap | Format |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for split, value in report["ringkasan"].items():
        lines.append(
            f"| {split} | {value['kasus']} | {value['butir']} | {value['akurasi_periode']} | "
            f"{value['akurasi_urutan_pasangan']} | {value['akurasi_polaritas']} | "
            f"{value['halusinasi']} | {value['kelengkapan_negatif']} | "
            f"{value['kepatuhan_format']} |"
        )
    for case in report["kasus"]:
        lines += ["", f"## {case['id']} ({case['split']})", "", "```", *case["keluaran"], "```"]
        if case["selisih"]:
            lines += ["", "| Butir | Periode emas | Periode | Polaritas emas | Polaritas |"]
            lines += ["| --- | --- | --- | --- | --- |"]
            lines += [
                f"| {miss['teks']} | {miss['periode_emas']} | {miss['periode']} | "
                f"{miss['polaritas_emas'] or '(tanpa)'} | {miss['polaritas'] or '(tanpa)'} |"
                for miss in case["selisih"]
            ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluasi komposer Subjektif per periode")
    parser.add_argument("--split", default="train,validation")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--out", type=Path, default=None)
    options = parser.parse_args()
    payload = json.loads(options.dataset.read_text(encoding="utf-8"))
    splits = options.split.split(",")
    cases = [score_case(case) for case in payload["cases"] if case["split"] in splits]
    report = {
        "tanggal": date.today().isoformat(),
        "dataset": options.dataset.name,
        "status": payload["status"],
        "ringkasan": {
            split: summarize([case for case in cases if case["split"] == split]) for split in splits
        },
        "kasus": cases,
    }
    if options.out is not None:
        options.out.mkdir(parents=True, exist_ok=True)
        stem = options.out / f"{report['tanggal']}-subjektif-{'-'.join(splits)}"
        stem.with_suffix(".json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        stem.with_suffix(".md").write_text(markdown(report), encoding="utf-8")
    print(json.dumps(report["ringkasan"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
