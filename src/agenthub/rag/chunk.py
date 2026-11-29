"""Decoupage des documents Markdown par section, avec chevauchement.

Les documents n'ont pas de pages physiques : le numero de section sert de repere
de page, ce qui donne a l'utilisateur une ancre precise dans le document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass(frozen=True)
class Chunk:
    document: str
    section: str
    page: int
    text: str


def _split_sections(markdown: str) -> list[tuple[str, str]]:
    """Retourne une liste (titre_section, corps)."""
    sections: list[tuple[str, list[str]]] = []
    current_title = "Introduction"
    current_body: list[str] = []
    for line in markdown.splitlines():
        m = _HEADING.match(line)
        if m:
            if current_body:
                sections.append((current_title, current_body))
            current_title = m.group(2).strip()
            current_body = []
        else:
            current_body.append(line)
    if current_body:
        sections.append((current_title, current_body))
    return [(title, "\n".join(body).strip()) for title, body in sections if "".join(body).strip()]


def _windows(text: str, max_chars: int, overlap: int) -> list[str]:
    """Decoupe un texte long en fenetres qui se chevauchent, aux frontieres de phrase."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            cut = text.rfind(". ", start, end)
            if cut > start + max_chars // 2:
                end = cut + 1
        pieces.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [p for p in pieces if p]


def chunk_document(document: str, markdown: str, max_chars: int, overlap: int) -> list[Chunk]:
    """Decoupe un document en passages avec metadonnees."""
    chunks: list[Chunk] = []
    for page, (title, body) in enumerate(_split_sections(markdown), start=1):
        for window in _windows(body, max_chars, overlap):
            chunks.append(Chunk(document=document, section=title, page=page, text=window))
    return chunks
