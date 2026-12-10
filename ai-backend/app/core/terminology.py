import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from hashlib import blake2s
from math import sqrt
from pathlib import Path
from struct import pack, unpack
from typing import Protocol

from rapidfuzz.fuzz import WRatio

from app.api.schemas import Candidate, CodeRef, CodeSystem, TerminologyStatus
from app.core.llm import LLMError, OllamaClient
from app.core.validate import normalize

FIXTURE_EMBEDDING = "fixture-trigram-v1"


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class FixtureEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        embeddings = []
        for text in texts:
            vector = [0.0] * 128
            words = f" {normalize(text)} "
            for start in range(len(words) - 2):
                digest = blake2s(words[start : start + 3].encode(), digest_size=2).digest()
                vector[digest[0] % len(vector)] += 1 if digest[1] & 1 else -1
            embeddings.append(vector)
        return embeddings


class VerifiedEmbedder:
    def __init__(self, ollama: OllamaClient, version: str) -> None:
        self.ollama = ollama
        self.version = version

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self.ollama.identify() != self.version:
            raise LLMError("terminology_embedding_version_mismatch")
        return self.ollama.embed(texts)


def unit_vector(vector: list[float]) -> list[float]:
    magnitude = sqrt(sum(value * value for value in vector))
    return [value / magnitude for value in vector] if magnitude else vector


def encode_embedding(vector: list[float]) -> bytes:
    return pack(f"<{len(vector)}f", *unit_vector(vector))


class Terminology:
    def __init__(self, path: Path, embedder: Embedder) -> None:
        self.path = path.resolve()
        self.embedder = embedder

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
        finally:
            connection.close()

    def embedding_model(self) -> str:
        with self.connection() as connection:
            row = connection.execute("SELECT embedding_model FROM metadata").fetchone()
        if row is None:
            raise sqlite3.DatabaseError("terminology_metadata_missing")
        return str(row["embedding_model"])

    def status(self) -> list[TerminologyStatus]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT system, version, count(*) AS count FROM entries GROUP BY system, version"
            ).fetchall()
        return [
            TerminologyStatus(code=row["system"], version=row["version"], count=row["count"])
            for row in rows
        ]

    def lookup(self, system: CodeSystem, code: str) -> CodeRef | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT code, display FROM entries WHERE system = ? AND code = ? COLLATE NOCASE",
                (system, code),
            ).fetchone()
        return CodeRef(code=row["code"], display=row["display"]) if row else None

    def search(self, system: CodeSystem, query: str, limit: int) -> list[Candidate]:
        cleaned = normalize(query)
        if len(cleaned) < 2:
            return []
        exact = self.lookup(system, query.strip())
        if exact:
            return [Candidate(**exact.model_dump(), sim=1.0)]
        tokens = " OR ".join(f'"{word}"*' for word in cleaned.split()[:20])
        with self.connection() as connection:
            ranked = connection.execute(
                """
                SELECT entries.id FROM entries_fts
                JOIN entries ON entries.id = entries_fts.rowid
                WHERE entries_fts MATCH ? AND entries.system = ?
                ORDER BY bm25(entries_fts), entries.code LIMIT 100
                """,
                (tokens, system),
            ).fetchall()
            rank = {row["id"]: index for index, row in enumerate(ranked)}
            needle = unit_vector(self.embedder.embed([cleaned])[0])
            decode = f"<{len(needle)}f"
            candidates = []
            for row in connection.execute(
                "SELECT id, code, display, search_text, embedding FROM entries WHERE system = ?",
                (system,),
            ):
                if len(row["embedding"]) != len(needle) * 4:
                    raise sqlite3.DatabaseError("terminology_embedding_mismatch")
                vector = unpack(decode, row["embedding"])
                semantic = max(0, sum(a * b for a, b in zip(needle, vector, strict=True)))
                lexical = WRatio(cleaned, row["search_text"]) / 100
                position = rank.get(row["id"])
                bm25 = 1 / (1 + position * 0.08) if position is not None else 0.0
                if bm25 or lexical >= 0.63 or semantic >= 0.63:
                    score = min(1.0, 0.55 * lexical + 0.25 * semantic + 0.20 * bm25)
                    candidates.append(
                        Candidate(code=row["code"], display=row["display"], sim=score)
                    )
        return sorted(candidates, key=lambda item: (-item.sim, item.code))[:limit]
