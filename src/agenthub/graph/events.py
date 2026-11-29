"""Evenements de flux emis par les noeuds via le writer LangGraph."""

from __future__ import annotations

from typing import Any

from agenthub.domain import ApprovalRequest, Source, ToolInvocation


def route_event(route: str) -> dict[str, Any]:
    return {"type": "route", "value": route}


def token_event(text: str) -> dict[str, Any]:
    return {"type": "token", "value": text}


def source_event(source: Source) -> dict[str, Any]:
    return {"type": "source", "value": source.model_dump()}


def tool_event(tool: ToolInvocation) -> dict[str, Any]:
    return {"type": "tool", "value": tool.model_dump()}


def approval_event(approval: ApprovalRequest) -> dict[str, Any]:
    return {"type": "approval_required", "value": approval.model_dump()}
