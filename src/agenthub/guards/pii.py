"""Detection et masquage des donnees personnelles."""

from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email", re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")),
    ("iban", re.compile(r"\bFR\d{2}[ ]?(?:\d{4}[ ]?){5}\d{3}\b", re.IGNORECASE)),
    # Numero de securite sociale francais (NIR) : 15 chiffres, espaces tolerees.
    ("secu", re.compile(r"\b[12][ ]?\d{2}[ ]?\d{2}[ ]?\d{2}[ ]?\d{3}[ ]?\d{3}[ ]?\d{2}\b")),
    ("telephone", re.compile(r"(?:(?:\+33|0)\s?[1-9])(?:[\s.-]?\d{2}){4}")),
]


def mask_pii(text: str) -> tuple[str, list[str]]:
    """Remplace les donnees personnelles par un marqueur. Retourne (texte, categories)."""
    found: list[str] = []
    masked = text
    for label, pattern in _PATTERNS:
        if pattern.search(masked):
            found.append(label)
            masked = pattern.sub(f"[{label} masque]", masked)
    return masked, found
