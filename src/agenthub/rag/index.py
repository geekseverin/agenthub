"""Pipeline d'indexation : lecture, decoupage, embeddings, stockage."""

from __future__ import annotations

from pathlib import Path

from agenthub.config import RagConfig
from agenthub.llm.base import LLMClient
from agenthub.logging_setup import get_logger
from agenthub.rag.chunk import Chunk, chunk_document
from agenthub.rag.store import DocumentStore

log = get_logger("rag.index")

# Taille des lots d'embeddings, pour menager les limites de debit du modele.
_BATCH = 32


def _embed_in_batches(llm: LLMClient, texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), _BATCH):
        out.extend(llm.embed(texts[i : i + _BATCH]))
    return out


def index_collection(
    llm: LLMClient, store: DocumentStore, collection: str, docs_dir: Path, cfg: RagConfig
) -> int:
    """Indexe tous les fichiers .md d'un dossier dans une collection. Retourne le nombre
    de passages."""
    chunks: list[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        markdown = path.read_text(encoding="utf-8")
        chunks.extend(
            chunk_document(path.name, markdown, cfg.chunk_max_chars, cfg.chunk_overlap_chars)
        )
    if not chunks:
        log.warning("collection_vide", collection=collection, dossier=str(docs_dir))
        return 0
    embeddings = _embed_in_batches(llm, [c.text for c in chunks])
    store.clear(collection)
    store.add(collection, chunks, embeddings)
    log.info("collection_indexee", collection=collection, passages=len(chunks))
    return len(chunks)


def index_all(
    llm: LLMClient, store: DocumentStore, docs_root: Path, cfg: RagConfig
) -> dict[str, int]:
    """Indexe chaque sous-dossier de docs_root comme une collection distincte."""
    result: dict[str, int] = {}
    for sub in sorted(p for p in docs_root.iterdir() if p.is_dir()):
        result[sub.name] = index_collection(llm, store, sub.name, sub, cfg)
    return result
