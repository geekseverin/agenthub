"""Structures communes aux outils : contexte, resultat, droits, registre."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel

from agenthub.config import Role
from agenthub.db.repo import SiRepository
from agenthub.domain import UserContext


@dataclass
class ToolContext:
    """Contexte d'execution d'un outil. Le role vient de l'identite authentifiee."""

    user: UserContext
    repo: SiRepository


class ToolResult(BaseModel):
    """Resultat d'un outil, destine a etre resume par l'assistant."""

    ok: bool
    message: str
    data: dict[str, object] = {}


class ToolDenied(Exception):
    """Levee quand le role n'autorise pas l'outil."""


@dataclass
class ToolSpec:
    nom: str
    description: str
    roles: tuple[Role, ...]
    writes: bool
    func: Callable[..., ToolResult]


@dataclass
class ToolRegistry:
    specs: dict[str, ToolSpec] = field(default_factory=dict)

    def register(self, spec: ToolSpec) -> None:
        self.specs[spec.nom] = spec

    def get(self, nom: str) -> ToolSpec:
        if nom not in self.specs:
            raise KeyError(f"outil inconnu : {nom}")
        return self.specs[nom]

    def allowed(self, nom: str, role: Role) -> bool:
        return role in self.get(nom).roles
