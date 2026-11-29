"""Decoupage des documents."""

from __future__ import annotations

from agenthub.rag.chunk import chunk_document

_DOC = """# Titre

## Section A
Phrase une. Phrase deux.

## Section B
Contenu de la section B avec assez de texte pour exister.
"""


def test_decoupe_par_section() -> None:
    chunks = chunk_document("doc.md", _DOC, max_chars=1000, overlap=100)
    sections = {c.section for c in chunks}
    assert "Section A" in sections
    assert "Section B" in sections
    assert all(c.document == "doc.md" for c in chunks)
    assert all(c.page >= 1 for c in chunks)


def test_fenetres_avec_chevauchement() -> None:
    long_text = "# T\n\n## S\n" + ". ".join(f"phrase {i}" for i in range(200))
    chunks = chunk_document("d.md", long_text, max_chars=200, overlap=50)
    assert len(chunks) > 1
    assert all(len(c.text) <= 260 for c in chunks)
