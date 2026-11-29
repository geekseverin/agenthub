"""Recherche documentaire avec le modele factice."""

from __future__ import annotations

from pathlib import Path

from agenthub.config import RagConfig
from agenthub.llm.fake import FakeLLMClient
from agenthub.rag.index import index_all
from agenthub.rag.retrieve import Retriever
from agenthub.rag.store import InMemoryDocumentStore

_DOCS = Path("data/docs")
_RAG = RagConfig(
    chunk_max_chars=1100,
    chunk_overlap_chars=150,
    top_k=5,
    relevance_threshold=0.58,
    fake_relevance_threshold=0.30,
)


def _retriever(threshold: float) -> Retriever:
    llm = FakeLLMClient("g", "e", 1536)
    store = InMemoryDocumentStore()
    index_all(llm, store, _DOCS, _RAG)
    return Retriever(llm, store, top_k=5, threshold=threshold)


def test_trouve_passage_pertinent() -> None:
    r = _retriever(0.30)
    sources = r.retrieve("rh", "combien de jours de teletravail par semaine")
    assert sources
    assert sources[0].numero == 1
    assert sources[0].page >= 1


def test_seuil_haut_rejette_tout() -> None:
    r = _retriever(0.99)
    assert r.retrieve("rh", "question quelconque sans correspondance exacte") == []


def test_question_hors_sujet_peu_de_sources() -> None:
    r = _retriever(0.30)
    sources = r.retrieve("rh", "politique sur les animaux domestiques au bureau")
    # Aucun document ne traite ce sujet : les correspondances restent faibles.
    assert all(s.score < 0.5 for s in sources)
