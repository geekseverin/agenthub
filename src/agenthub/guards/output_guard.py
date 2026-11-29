"""Garde de sortie : citations valides, pas d'identifiant interne."""

from __future__ import annotations

import re

from pydantic import BaseModel

from agenthub.domain import Source

_CITATION = re.compile(r"\[(\d+)\]")
# Identifiants internes d'utilisateur (emp-014, sav-002, it-001). TK- et CMD- sont legitimes.
_INTERNAL_ID = re.compile(r"\b(?:emp|sav|it)-\d{3}\b", re.IGNORECASE)


class OutputGuardResult(BaseModel):
    answer: str
    sources: list[Source]
    flags: list[str]


def guard_output(answer: str, sources: list[Source]) -> OutputGuardResult:
    """Valide une reponse : supprime les citations fantomes et les identifiants internes."""
    flags: list[str] = []
    valides = {s.numero for s in sources}

    cites = {int(n) for n in _CITATION.findall(answer)}
    fantomes = cites - valides
    cleaned = answer
    if fantomes:
        flags.append("citation_invalide")
        for n in fantomes:
            cleaned = cleaned.replace(f"[{n}]", "")

    if _INTERNAL_ID.search(cleaned):
        flags.append("identifiant_interne")
        cleaned = _INTERNAL_ID.sub("[identifiant masque]", cleaned)

    # On ne garde que les sources reellement citees, si au moins une citation existe.
    citees = cites & valides
    sources_finales = [s for s in sources if s.numero in citees] if citees else sources
    if sources and not citees:
        flags.append("sans_citation")

    return OutputGuardResult(answer=cleaned.strip(), sources=sources_finales, flags=flags)
