"""Magasin de passages : interface et implementation en memoire."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod

from pydantic import BaseModel

from agenthub.rag.chunk import Chunk


class StoredPassage(BaseModel):
    document: str
    section: str
    page: int
    contenu: str


class Scored(BaseModel):
    passage: StoredPassage
    score: float


class DocumentStore(ABC):
    """Stockage et recherche de passages par similarite."""

    @abstractmethod
    def add(self, collection: str, chunks: list[Chunk], embeddings: list[list[float]]) -> None: ...

    @abstractmethod
    def search(self, collection: str, query_embedding: list[float], top_k: int) -> list[Scored]: ...

    @abstractmethod
    def count(self, collection: str) -> int: ...

    @abstractmethod
    def clear(self, collection: str) -> None: ...


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class InMemoryDocumentStore(DocumentStore):
    """Recherche exacte en memoire, pour les tests et le mode hors infrastructure."""

    def __init__(self) -> None:
        self._data: dict[str, list[tuple[StoredPassage, list[float]]]] = {}

    def add(self, collection: str, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        bucket = self._data.setdefault(collection, [])
        for chunk, emb in zip(chunks, embeddings, strict=True):
            passage = StoredPassage(
                document=chunk.document,
                section=chunk.section,
                page=chunk.page,
                contenu=chunk.text,
            )
            bucket.append((passage, emb))

    def search(self, collection: str, query_embedding: list[float], top_k: int) -> list[Scored]:
        bucket = self._data.get(collection, [])
        scored = [Scored(passage=p, score=_cosine(query_embedding, emb)) for p, emb in bucket]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored[:top_k]

    def count(self, collection: str) -> int:
        return len(self._data.get(collection, []))

    def clear(self, collection: str) -> None:
        self._data.pop(collection, None)
