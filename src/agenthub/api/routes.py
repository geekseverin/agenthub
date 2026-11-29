"""Points d'entree de l'API."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sse_starlette.sse import EventSourceResponse

from agenthub.api.auth import resolve_user
from agenthub.api.schemas import ApprovalDecision, AssistantInfo, ChatRequest, ProfileInfo
from agenthub.api.sse import bridge_events
from agenthub.domain import UserContext

router = APIRouter()

CurrentUser = Annotated[UserContext, Depends(resolve_user)]


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/v1/profiles")
async def profiles(request: Request) -> list[ProfileInfo]:
    ctx = request.app.state.context
    return [ProfileInfo(key=p.key, nom=p.nom, role=p.role) for p in ctx.config.demo_profiles]


@router.get("/v1/assistants")
async def assistants(request: Request, user: CurrentUser) -> list[AssistantInfo]:
    ctx = request.app.state.context
    return [
        AssistantInfo(nom=a.nom, libelle=a.libelle, description=a.description)
        for a in ctx.assistants.values()
    ]


@router.get("/v1/conversations/{conversation_id}")
async def conversation(request: Request, conversation_id: str, user: CurrentUser) -> dict[str, Any]:
    engine = request.app.state.engine
    values = engine.state_values(conversation_id)
    return {"conversation_id": conversation_id, "messages": values.get("messages", [])}


@router.post("/v1/chat")
async def chat(request: Request, body: ChatRequest, user: CurrentUser) -> EventSourceResponse:
    engine = request.app.state.engine

    def factory():  # type: ignore[no-untyped-def]
        return engine.stream_turn(user, body.message, body.conversation_id)

    return EventSourceResponse(bridge_events(factory, conversation_id=body.conversation_id))


@router.post("/v1/approvals/{conversation_id}")
async def approve(
    request: Request, conversation_id: str, body: ApprovalDecision, user: CurrentUser
) -> EventSourceResponse:
    engine = request.app.state.engine
    decision = body.model_dump(exclude_none=True)

    def factory():  # type: ignore[no-untyped-def]
        return engine.resume_turn(decision, conversation_id)

    return EventSourceResponse(bridge_events(factory, conversation_id=conversation_id))
