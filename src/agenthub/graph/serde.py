"""Serialiseur du checkpointer, autorisant explicitement nos types metier."""

from __future__ import annotations

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

# Types de agenthub.domain stockes dans l'etat du graphe et persistes.
_DOMAIN_TYPES = {
    ("agenthub.domain", name)
    for name in ("UserContext", "Source", "ToolInvocation", "ApprovalRequest", "Usage")
}


def make_serde() -> JsonPlusSerializer:
    return JsonPlusSerializer(allowed_msgpack_modules=_DOMAIN_TYPES)
