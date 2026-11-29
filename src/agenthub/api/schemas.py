"""Contrats d'echange de l'API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1)


class ApprovalDecision(BaseModel):
    approved: bool
    # Le demandeur peut ajuster la carte avant de valider.
    titre: str | None = None
    description: str | None = None
    priorite: str | None = None


class AssistantInfo(BaseModel):
    nom: str
    libelle: str
    description: str


class ProfileInfo(BaseModel):
    key: str
    nom: str
    role: str
