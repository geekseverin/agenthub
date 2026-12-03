"""Contrat commun a tous les clients de modele (reel ou factice)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator

from pydantic import BaseModel

from agenthub.domain import Usage


class LLMError(RuntimeError):
    """Erreur claire remontee a l'appelant quand un fournisseur de modele echoue."""


class LLMResult(BaseModel):
    """Resultat d'une generation non streamee."""

    text: str
    usage: Usage


class LLMClient(ABC):
    """Interface minimale dont dependent le routeur, les assistants et l'evaluation.

    Toute la logique metier parle a cette interface, jamais au SDK directement,
    ce qui permet d'injecter un modele factice pour des tests rapides.
    """

    generation_model: str
    embedding_model: str
    embedding_dim: int

    @abstractmethod
    def generate(self, system: str, user: str, *, temperature: float | None = None) -> LLMResult:
        """Genere une reponse complete."""

    @abstractmethod
    def stream(
        self, system: str, user: str, usage: Usage, *, temperature: float | None = None
    ) -> Iterator[str]:
        """Genere en flux, token par token. Remplit `usage` a la fin."""

    @abstractmethod
    def generate_structured(
        self, system: str, user: str, schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]:
        """Genere une sortie conforme a un schema Pydantic (JSON valide)."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Calcule les embeddings d'une liste de textes."""

    @abstractmethod
    def list_models(self) -> list[str]:
        """Liste les identifiants de modeles disponibles."""
