"""Noeud routeur : sortie structuree, droits d'acces, jamais de texte libre."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from langgraph.config import get_stream_writer

from agenthub.config import AssistantConfig
from agenthub.domain import RouteDecision
from agenthub.graph.events import route_event
from agenthub.graph.state import HubState
from agenthub.llm.base import LLMClient


def make_input_guard_node(max_chars: int) -> Callable[[HubState], dict[str, Any]]:
    """Noeud garde d'entree : nettoyage, masquage, detection d'injection."""
    from agenthub.guards import guard_input

    def node(state: HubState) -> dict[str, Any]:
        result = guard_input(state["question_raw"], max_chars)
        return {"question": result.message, "flags": result.flags}

    return node


def make_router_node(
    llm: LLMClient, router_prompt: str, assistants: dict[str, AssistantConfig]
) -> Callable[[HubState], dict[str, Any]]:
    """Noeud routeur : classe la question et applique les droits par role."""

    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        # Une tentative d'injection detectee en amont force un refus, sans appeler le modele.
        if "injection" in state["flags"]:
            writer(route_event("refus"))
            return {"route": "refus"}

        decision_obj, usage = llm.generate_structured(
            router_prompt, state["question"], RouteDecision
        )
        decision = cast(RouteDecision, decision_obj)
        route: str = decision.route

        # Droit d'acces a l'assistant, cote serveur, a partir du role authentifie.
        if route in assistants:
            allowed = state["user"].role in assistants[route].roles_autorises
            if not allowed:
                route = "refus"

        writer(route_event(route))
        return {"route": route, "usage": usage}

    return node


def route_selector(state: HubState) -> str:
    """Fonction d'aiguillage pour les aretes conditionnelles."""
    return state["route"] or "refus"
