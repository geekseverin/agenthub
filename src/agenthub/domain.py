"""Types metier partages, independants du cadre d'agents et de l'API."""

from __future__ import annotations

from pydantic import BaseModel, Field

from agenthub.config import Role, Route


class UserContext(BaseModel):
    """Identite authentifiee. Le role vient d'ici, jamais du texte du message."""

    user_id: str
    nom: str
    role: Role


class Source(BaseModel):
    """Passage de document cite dans une reponse."""

    numero: int
    document: str
    section: str
    page: int | None = None
    extrait: str
    score: float = 0.0


class ToolInvocation(BaseModel):
    """Trace d'un appel d'outil, pour le panneau Coulisses et l'audit."""

    nom: str
    arguments: dict[str, object] = Field(default_factory=dict)
    ok: bool
    resume: str


class ApprovalRequest(BaseModel):
    """Demande de validation humaine avant une ecriture."""

    id: str
    outil: str
    titre: str
    description: str
    priorite: str = "normale"
    auteur: str


class Usage(BaseModel):
    """Comptabilite des jetons et du cout estime."""

    prompt_tokens: int = 0
    output_tokens: int = 0
    cost_eur: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.output_tokens

    def add(self, other: Usage) -> None:
        self.prompt_tokens += other.prompt_tokens
        self.output_tokens += other.output_tokens
        self.cost_eur += other.cost_eur


class RouteDecision(BaseModel):
    """Sortie structuree du routeur. Jamais de texte libre."""

    route: Route
    raison: str = ""
