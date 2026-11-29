"""Recherche documentaire et construction des citations."""

from __future__ import annotations

from agenthub.domain import Source
from agenthub.llm.base import LLMClient
from agenthub.rag.store import DocumentStore


class Retriever:
    """Transforme une question en passages cites, filtres par seuil de pertinence."""

    def __init__(
        self, llm: LLMClient, store: DocumentStore, *, top_k: int, threshold: float
    ) -> None:
        self._llm = llm
        self._store = store
        self._top_k = top_k
        self._threshold = threshold

    def retrieve(self, collection: str, query: str) -> list[Source]:
        """Retourne les passages pertinents, numerotes a partir de 1."""
        embedding = self._llm.embed([query])[0]
        scored = self._store.search(collection, embedding, self._top_k)
        retenus = [s for s in scored if s.score >= self._threshold]
        return [
            Source(
                numero=i,
                document=s.passage.document,
                section=s.passage.section,
                page=s.passage.page,
                extrait=s.passage.contenu,
                score=round(s.score, 4),
            )
            for i, s in enumerate(retenus, start=1)
        ]
