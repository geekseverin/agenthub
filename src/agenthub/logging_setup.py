"""Journalisation structuree (structlog), sans donnees personnelles ni secrets."""

from __future__ import annotations

import logging
import re
from typing import Any

import structlog
from structlog.typing import EventDict, WrappedLogger

# Motifs grossiers de donnees sensibles a masquer dans les journaux.
_EMAIL = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PHONE = re.compile(r"(?:(?:\+33|0)\s?[1-9])(?:[\s.-]?\d{2}){4}")
_SECRET_KEYS = {
    "gemini_api_key",
    "openai_api_key",
    "api_key",
    "authorization",
    "x-api-key",
    "password",
    "key",
}


def _redact(_logger: WrappedLogger, _name: str, event: EventDict) -> EventDict:
    """Masque secrets et donnees personnelles dans les evenements de journal."""
    for k in list(event.keys()):
        if k.lower() in _SECRET_KEYS:
            event[k] = "***"
        elif isinstance(event[k], str):
            event[k] = _PHONE.sub("[tel]", _EMAIL.sub("[email]", event[k]))
    return event


def configure_logging(level: str = "info") -> None:
    """Configure structlog en sortie JSON et redirige la stdlib."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(format="%(message)s", level=log_level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _redact,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
