"""Etat partage du graphe d'orchestration."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from agenthub.config import Route
from agenthub.domain import ApprovalRequest, Source, ToolInvocation, Usage, UserContext


def _add_usage(a: Usage, b: Usage) -> Usage:
    total = Usage(**a.model_dump())
    total.add(b)
    return total


class HubState(TypedDict, total=False):
    """Etat d'une conversation, persiste par le checkpointer et identifie par thread_id."""

    # Historique (role, contenu), concatene au fil des tours.
    messages: Annotated[list[dict[str, str]], operator.add]
    user: UserContext
    question_raw: str
    question: str
    route: Route | None
    assistant: str | None
    sources: list[Source]
    answer: str
    flags: Annotated[list[str], operator.add]
    tool_log: Annotated[list[ToolInvocation], operator.add]
    usage: Annotated[Usage, _add_usage]
    pending_approval: ApprovalRequest | None
