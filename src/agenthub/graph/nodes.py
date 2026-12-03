"""Noeuds transverses : refus poli, validation humaine, garde de sortie."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from agenthub.domain import ToolInvocation
from agenthub.graph.assistants import _call_tool
from agenthub.graph.events import source_event, tool_event
from agenthub.graph.generate import stream_fixed
from agenthub.graph.state import HubState
from agenthub.guards import guard_output
from agenthub.tools.registry import ToolContext, ToolRegistry

_REFUS = (
    "Je ne peux pas repondre a cette demande, elle sort du cadre de mes missions "
    "(ressources humaines, commandes, informatique). Reformulez votre question, ou "
    "contactez l'accueil au poste 100."
)

_ACCUEIL = (
    "Bonjour {prenom}, je suis l'assistant interne de Fibre & Terroir. Je peux vous "
    "renseigner sur les ressources humaines (conges, teletravail, notes de frais, "
    "reglement), suivre vos commandes, et vous aider sur l'informatique (acces, VPN, "
    "materiel, tickets). Que puis-je faire pour vous ?"
)


def make_refus_node() -> Callable[[HubState], dict[str, Any]]:
    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        answer = stream_fixed(_REFUS, writer)
        return {"answer": answer, "sources": [], "assistant": "Hors perimetre"}

    return node


def make_accueil_node() -> Callable[[HubState], dict[str, Any]]:
    """Reponse chaleureuse aux salutations et demandes d'aide generale."""

    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        prenom = state["user"].nom.split()[0]
        answer = stream_fixed(_ACCUEIL.format(prenom=prenom), writer)
        return {"answer": answer, "sources": [], "assistant": "Accueil"}

    return node


def make_hitl_node(
    registry: ToolRegistry, repo_factory: Callable[[], object]
) -> Callable[[HubState], dict[str, Any]]:
    """Noeud de validation humaine : interrompt le graphe jusqu'a la decision."""

    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        approval = state["pending_approval"]
        assert approval is not None
        decision = interrupt({"approval": approval.model_dump()})
        approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)

        ctx = ToolContext(user=state["user"], repo=repo_factory())  # type: ignore[arg-type]
        if approved:
            # Le demandeur a pu ajuster la carte avant de valider.
            overrides = decision if isinstance(decision, dict) else {}
            res = _call_tool(
                registry,
                "creer_ticket",
                ctx,
                titre=overrides.get("titre") or approval.titre,
                description=overrides.get("description") or approval.description,
                priorite=overrides.get("priorite") or approval.priorite,
            )
            inv = ToolInvocation(nom="creer_ticket", ok=res.ok, resume=res.message)
            writer(tool_event(inv))
            answer = stream_fixed(res.message, writer)
            return {
                "answer": answer,
                "tool_log": [inv],
                "pending_approval": None,
                "assistant": "Support informatique",
            }
        answer = stream_fixed(
            "Tres bien, aucun ticket n'a ete cree. Dites-moi si vous souhaitez autre chose.",
            writer,
        )
        return {"answer": answer, "pending_approval": None, "assistant": "Support informatique"}

    return node


def make_output_guard_node() -> Callable[[HubState], dict[str, Any]]:
    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        guarded = guard_output(state.get("answer", ""), state.get("sources", []))
        for s in guarded.sources:
            writer(source_event(s))
        return {
            "answer": guarded.answer,
            "sources": guarded.sources,
            "flags": guarded.flags,
            "messages": [{"role": "assistant", "content": guarded.answer}],
        }

    return node
