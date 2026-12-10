import argparse
import json
from pathlib import Path

from pydantic import TypeAdapter

from app.api.schemas import CodeSystem, Contract
from app.core.terminology import FIXTURE_EMBEDDING, FixtureEmbedder, Terminology


class GoldCase(Contract):
    system: CodeSystem
    query: str
    code: str


def main() -> None:
    parser = argparse.ArgumentParser(description="Ukur pemeringkatan terminologi fiktif")
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    index = Terminology(args.database, FixtureEmbedder())
    if index.embedding_model() != FIXTURE_EMBEDDING:
        parser.error("Pakai database yang diproduksi dari --fixture")
    source = Path(__file__).parent / "datasets" / "codes_emas_fiktif.json"
    gold = TypeAdapter(list[GoldCase]).validate_json(source.read_bytes())
    cases = []
    for item in gold:
        if index.lookup(item.system, item.code) is None:
            raise ValueError(f"Kode emas absen dari fixture {item.system}")
        candidates = [result.code for result in index.search(item.system, item.query, 5)]
        cases.append(
            {
                **item.model_dump(),
                "candidates": candidates,
                "top_1": candidates[:1] == [item.code],
                "top_5": item.code in candidates,
            }
        )
    by_system = []
    for system in sorted({item.system for item in gold}):
        group = [row for row in cases if row["system"] == system]
        by_system.append(
            {
                "system": system,
                "count": len(group),
                "top_1": sum(row["top_1"] for row in group) / len(group),
                "top_5": sum(row["top_5"] for row in group) / len(group),
            }
        )
    report = {
        "fixture": True,
        "embedding": FIXTURE_EMBEDDING,
        "cases": cases,
        "by_system": by_system,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(by_system, ensure_ascii=False))


if __name__ == "__main__":
    main()
