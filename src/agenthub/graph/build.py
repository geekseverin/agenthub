"""Assemblage du graphe LangGraph."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph

from agenthub.config import AssistantConfig
from agenthub.graph.assistants import make_assistant_node
from agenthub.graph.nodes import (
    make_accueil_node,
    make_hitl_node,
    make_output_guard_node,
    make_refus_node,
)
from agenthub.graph.router import make_input_guard_node, make_router_node, route_selector
from agenthub.graph.state import HubState
from agenthub.llm.base import LLMClient
from agenthub.rag.retrieve import Retriever
from agenthub.tools.registry import ToolRegistry


def _it_selector(state: HubState) -> str:
    return "hitl" if state.get("pending_approval") else "garde_sortie"


def build_graph(
    *,
    llm: LLMClient,
    assistants: dict[str, AssistantConfig],
    prompts: dict[str, str],
    retrievers: dict[str, Retriever],
    registry: ToolRegistry,
    repo: object,
    max_chars: int,
    checkpointer: Any,
) -> Any:
    """Construit et compile le graphe d'orchestration."""
    repo_factory: Callable[[], object] = lambda: repo  # noqa: E731

    g: StateGraph[HubState, None, HubState, HubState] = StateGraph(HubState)
    # Les noeuds sont types en interne ; a la frontiere LangGraph on les passe en Any.
    nodes: dict[str, Any] = {
        "garde_entree": make_input_guard_node(max_chars),
        "routeur": make_router_node(llm, prompts["router"], assistants),
        "refus": make_refus_node(),
        "accueil": make_accueil_node(),
        "hitl": make_hitl_node(registry, repo_factory),
        "garde_sortie": make_output_guard_node(),
    }
    for nom in ("rh", "commandes", "it"):
        nodes[nom] = make_assistant_node(
            nom, prompts[nom], assistants[nom], llm, retrievers.get(nom), registry, repo_factory
        )
    for nom, fn in nodes.items():
        g.add_node(nom, fn)

    g.add_edge(START, "garde_entree")
    g.add_edge("garde_entree", "routeur")
    g.add_conditional_edges(
        "routeur",
        route_selector,
        {
            "rh": "rh",
            "commandes": "commandes",
            "it": "it",
            "accueil": "accueil",
            "refus": "refus",
        },
    )
    g.add_edge("rh", "garde_sortie")
    g.add_edge("commandes", "garde_sortie")
    g.add_conditional_edges("it", _it_selector, {"hitl": "hitl", "garde_sortie": "garde_sortie"})
    g.add_edge("hitl", "garde_sortie")
    g.add_edge("refus", "garde_sortie")
    g.add_edge("accueil", "garde_sortie")
    g.add_edge("garde_sortie", END)
    return g.compile(checkpointer=checkpointer)
