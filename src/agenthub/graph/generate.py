"""Helpers de generation et de construction de prompt, partages par les noeuds."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from agenthub.domain import Source, Usage
from agenthub.graph.events import token_event
from agenthub.llm.base import LLMClient

Writer = Callable[[dict[str, Any]], None]


def build_user_prompt(question: str, sources: list[Source], tool_blocks: list[str]) -> str:
    """Compose le message utilisateur envoye au modele : question, passages, outils."""
    parts = [f"Question : {question}"]
    if sources:
        parts.append("\nPassages numerotes :")
        for s in sources:
            parts.append(f"[{s.numero}] ({s.document}, {s.section}, p.{s.page}) : {s.extrait}")
    for block in tool_blocks:
        parts.append(f"\nResultat outil : {block}")
    return "\n".join(parts)


def stream_answer(
    llm: LLMClient, system: str, user_prompt: str, writer: Writer, usage: Usage
) -> str:
    """Genere en flux et renvoie le texte complet."""
    chunks: list[str] = []
    for token in llm.stream(system, user_prompt, usage):
        chunks.append(token)
        writer(token_event(token))
    return "".join(chunks).strip()


def stream_fixed(text: str, writer: Writer) -> str:
    """Diffuse un texte fixe mot a mot, pour les reponses deterministes (refus, HITL)."""
    for i, word in enumerate(text.split(" ")):
        writer(token_event(word if i == 0 else " " + word))
    return text
