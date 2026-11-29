"""Magasin de passages sur PostgreSQL + pgvector."""

from __future__ import annotations

from typing import Any, cast

from pgvector import Vector
from psycopg_pool import ConnectionPool

from agenthub.rag.chunk import Chunk
from agenthub.rag.store import DocumentStore, Scored, StoredPassage


class PgDocumentStore(DocumentStore):
    """Recherche exacte par distance cosinus (operateur <=> de pgvector)."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def add(self, collection: str, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        rows = [
            (collection, c.document, c.section, c.page, c.text, Vector(e))
            for c, e in zip(chunks, embeddings, strict=True)
        ]
        with self._pool.connection() as conn, conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO passages (collection, document, section, page, contenu, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                rows,
            )
            conn.commit()

    def search(self, collection: str, query_embedding: list[float], top_k: int) -> list[Scored]:
        with self._pool.connection() as conn:
            rows = cast(
                list[dict[str, Any]],
                conn.execute(
                    "SELECT document, section, page, contenu, "
                    "1 - (embedding <=> %s) AS score "
                    "FROM passages WHERE collection = %s "
                    "ORDER BY embedding <=> %s LIMIT %s",
                    (Vector(query_embedding), collection, Vector(query_embedding), top_k),
                ).fetchall(),
            )
        return [
            Scored(
                passage=StoredPassage(
                    document=r["document"],
                    section=r["section"],
                    page=r["page"],
                    contenu=r["contenu"],
                ),
                score=float(r["score"]),
            )
            for r in rows
        ]

    def count(self, collection: str) -> int:
        with self._pool.connection() as conn:
            row = cast(
                "dict[str, Any] | None",
                conn.execute(
                    "SELECT count(*) AS n FROM passages WHERE collection = %s", (collection,)
                ).fetchone(),
            )
        return int(row["n"]) if row else 0

    def clear(self, collection: str) -> None:
        with self._pool.connection() as conn:
            conn.execute("DELETE FROM passages WHERE collection = %s", (collection,))
            conn.commit()
