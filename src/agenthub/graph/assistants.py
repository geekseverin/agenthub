"""Noeuds assistants : RAG, outils, intentions deterministes, generation."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from typing import Any

from langgraph.config import get_stream_writer

from agenthub.config import AssistantConfig
from agenthub.domain import ApprovalRequest, ToolInvocation, Usage
from agenthub.graph.events import approval_event, tool_event
from agenthub.graph.generate import build_user_prompt, stream_answer, stream_fixed
from agenthub.graph.state import HubState
from agenthub.llm.base import LLMClient
from agenthub.rag.retrieve import Retriever
from agenthub.tools.registry import ToolContext, ToolDenied, ToolRegistry, ToolResult

_ORDER = re.compile(r"\b\d{3,6}\b")
_BALANCE = (
    "solde de conge",
    "solde conge",
    "il me reste",
    "combien de jours de conge",
    "combien de conge",
    "mes conges restant",
    "jours de conges restant",
)
_IT_CONSULT = ("ou en est", "statut", "mes tickets", "suivi", "liste des ticket", "avance")
_IT_PROBLEM = (
    "bloque",
    "ne marche pas",
    "ne marche plus",
    "ne fonctionne pas",
    "ne fonctionne plus",
    "ne repond plus",
    "en panne",
    "panne",
    "casse",
    "plante",
    "impossible de",
    "hors service",
    "plus acces",
    "ne demarre",
    "creer un ticket",
    "ouvrir un ticket",
    "ouvre un ticket",
    "signaler",
    "en rade",
)
_IT_URGENT = ("urgent", "bloque", "plus acces", "ne peux plus travailler", "immediat")


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _call_tool(registry: ToolRegistry, nom: str, ctx: ToolContext, **kwargs: object) -> ToolResult:
    """Appelle un outil en transformant un refus de droit en resultat explicite."""
    try:
        return registry.get(nom).func(ctx, **kwargs)
    except ToolDenied as exc:
        return ToolResult(ok=False, message=f"Acces refuse : {exc}")


def make_assistant_node(
    name: str,
    prompt_text: str,
    cfg: AssistantConfig,
    llm: LLMClient,
    retriever: Retriever | None,
    registry: ToolRegistry,
    repo_factory: Callable[[], object],
) -> Callable[[HubState], dict[str, Any]]:
    """Construit le noeud d'un assistant a partir de sa configuration."""

    def node(state: HubState) -> dict[str, Any]:
        writer = get_stream_writer()
        usage = Usage()
        ctx = ToolContext(user=state["user"], repo=repo_factory())  # type: ignore[arg-type]
        question = state["question"]
        tool_blocks: list[str] = []
        tool_log: list[ToolInvocation] = []
        sources = []

        def record(nom: str, res: ToolResult, args: dict[str, object] | None = None) -> None:
            inv = ToolInvocation(nom=nom, arguments=args or {}, ok=res.ok, resume=res.message)
            tool_log.append(inv)
            writer(tool_event(inv))
            tool_blocks.append(res.message)

        if name == "commandes":
            m = _ORDER.search(question)
            if m is None:
                answer = stream_fixed(
                    "Pour suivre une commande, indiquez son numero, par exemple la commande 4521.",
                    writer,
                )
                return {"answer": answer, "sources": [], "assistant": cfg.libelle, "usage": usage}
            res = _call_tool(registry, "statut_commande", ctx, numero_commande=m.group(0))
            record("statut_commande", res, {"numero_commande": m.group(0)})

        elif name == "it":
            intent = _it_intent(question)
            if intent == "consulter":
                res = _call_tool(registry, "rechercher_ticket", ctx)
                record("rechercher_ticket", res)
            elif intent == "ticket":
                approval = _build_approval(state["user"].user_id, question)
                writer(approval_event(approval))
                return {"pending_approval": approval, "assistant": cfg.libelle, "usage": usage}
            elif retriever is not None:
                sources = retriever.retrieve(cfg.base_documents or name, question)

        elif name == "rh":
            if any(k in _norm(question) for k in _BALANCE):
                res = _call_tool(registry, "solde_conges", ctx)
                record("solde_conges", res)
            if retriever is not None:
                sources = retriever.retrieve(cfg.base_documents or name, question)

        # Sans source ni outil quand une source est exigee : on ne fabrique rien.
        if cfg.refus_si_sans_source and not sources and not tool_blocks:
            answer = stream_fixed(
                "Je n'ai pas trouve cette information dans les documents. Pour une "
                "reponse sure, contactez le service concerne a l'accueil.",
                writer,
            )
            return {"answer": answer, "sources": [], "assistant": cfg.libelle, "usage": usage}

        user_prompt = build_user_prompt(question, sources, tool_blocks)
        answer = stream_answer(llm, prompt_text, user_prompt, writer, usage)
        return {
            "answer": answer,
            "sources": sources,
            "assistant": cfg.libelle,
            "tool_log": tool_log,
            "usage": usage,
        }

    return node


def _it_intent(question: str) -> str:
    low = _norm(question)
    if "ticket" in low and any(k in low for k in _IT_CONSULT):
        return "consulter"
    if any(k in low for k in _IT_PROBLEM):
        return "ticket"
    return "info"


def _build_approval(user_id: str, question: str) -> ApprovalRequest:
    low = _norm(question)
    priorite = "haute" if any(k in low for k in _IT_URGENT) else "normale"
    titre = question.strip().rstrip(".")
    if len(titre) > 70:
        titre = titre[:67] + "..."
    # L'identifiant est fixe par l'API au thread_id ; placeholder ici.
    return ApprovalRequest(
        id="pending",
        outil="creer_ticket",
        titre=titre,
        description=question.strip(),
        priorite=priorite,
        auteur=user_id,
    )
