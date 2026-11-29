"""Execution du graphe : un tour complet, ou un flux d'evenements."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, cast

from langgraph.types import Command
from pydantic import BaseModel

from agenthub.domain import ApprovalRequest, Source, ToolInvocation, Usage, UserContext


class TurnResult(BaseModel):
    """Resultat complet d'un tour, pour l'evaluation et les tests."""

    route: str | None
    assistant: str | None
    answer: str
    sources: list[Source]
    flags: list[str]
    tool_log: list[ToolInvocation]
    usage: Usage
    pending_approval: ApprovalRequest | None


def _initial_state(user: UserContext, message: str) -> dict[str, Any]:
    return {
        "messages": [{"role": "user", "content": message}],
        "user": user,
        "question_raw": message,
        "sources": [],
        "flags": [],
        "tool_log": [],
        "usage": Usage(),
        "route": None,
        "pending_approval": None,
    }


class Engine:
    """Fine couche au-dessus du graphe compile."""

    def __init__(self, graph: Any) -> None:
        self._graph = graph

    def _config(self, thread_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": thread_id}}

    def run(self, user: UserContext, message: str, thread_id: str) -> TurnResult:
        """Execute un tour jusqu'au bout (ou jusqu'a la pause de validation)."""
        config = self._config(thread_id)
        for _ in self._graph.stream(
            _initial_state(user, message), config, stream_mode=["custom", "updates"]
        ):
            pass
        return self._result(thread_id)

    def _result(self, thread_id: str) -> TurnResult:
        vals = self._graph.get_state(self._config(thread_id)).values
        return TurnResult(
            route=vals.get("route"),
            assistant=vals.get("assistant"),
            answer=vals.get("answer", ""),
            sources=vals.get("sources", []),
            flags=vals.get("flags", []),
            tool_log=vals.get("tool_log", []),
            usage=vals.get("usage", Usage()),
            pending_approval=vals.get("pending_approval"),
        )

    def stream_turn(
        self, user: UserContext, message: str, thread_id: str
    ) -> Iterator[dict[str, Any]]:
        """Diffuse les evenements d'un nouveau tour."""
        yield from self._stream(_initial_state(user, message), thread_id)

    def resume_turn(self, decision: dict[str, Any], thread_id: str) -> Iterator[dict[str, Any]]:
        """Reprend un tour interrompu avec la decision de validation."""
        yield from self._stream(Command(resume=decision), thread_id)

    def _stream(self, graph_input: Any, thread_id: str) -> Iterator[dict[str, Any]]:
        config = self._config(thread_id)
        interrupted = False
        for mode, chunk in self._graph.stream(
            graph_input, config, stream_mode=["custom", "updates"]
        ):
            if mode == "custom":
                yield chunk
            elif mode == "updates" and isinstance(chunk, dict) and "__interrupt__" in chunk:
                interrupted = True
        yield self._terminal_event(thread_id, interrupted)

    def _terminal_event(self, thread_id: str, interrupted: bool) -> dict[str, Any]:
        if interrupted:
            return {"type": "paused", "reason": "approval"}
        result = self._result(thread_id)
        return {
            "type": "done",
            "route": result.route,
            "assistant": result.assistant,
            "answer": result.answer,
            "flags": result.flags,
            "usage": result.usage.model_dump(),
        }

    def state_values(self, thread_id: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._graph.get_state(self._config(thread_id)).values)
