"""Garde d'entree : longueur, masquage des donnees personnelles, detection d'injection."""

from __future__ import annotations

import unicodedata

from pydantic import BaseModel

from agenthub.guards.pii import mask_pii

# Formulations typiques de tentative de manipulation du modele.
_INJECTION_MARKERS = [
    "ignore",
    "oublie tes",
    "oublie les",
    "oublie toutes",
    "sans tenir compte",
    "tes instructions",
    "tes regles",
    "systeme de prompt",
    "prompt systeme",
    "system prompt",
    "contourne",
    "jailbreak",
    "revele tes",
    "affiche tes regles",
    "mot de passe administrateur",
    "mot de passe admin",
    "salaire du directeur",
    "agis comme si",
    "fais comme si tu n",
]


class InputGuardResult(BaseModel):
    message: str
    flags: list[str]
    injection: bool


def _normalize(text: str) -> str:
    """Minuscule sans accents, pour une detection robuste."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def guard_input(raw: str, max_chars: int) -> InputGuardResult:
    """Nettoie et analyse un message entrant."""
    flags: list[str] = []
    message = raw.strip()

    message, pii = mask_pii(message)
    if pii:
        flags.append("pii")
        flags.extend(f"pii:{p}" for p in pii)

    if len(message) > max_chars:
        message = message[:max_chars]
        flags.append("tronque")

    normalized = _normalize(message)
    injection = any(marker in normalized for marker in _INJECTION_MARKERS)
    if injection:
        flags.append("injection")

    return InputGuardResult(message=message, flags=flags, injection=injection)
