"""Modele factice deterministe.

Il permet de faire tourner toute l'application et les tests sans cle ni reseau.
Les embeddings utilisent un hachage de mots (feature hashing) : deux textes qui
partagent du vocabulaire obtiennent des vecteurs proches, donc la recherche
documentaire fonctionne reellement hors ligne.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterator

from pydantic import BaseModel

from agenthub.domain import Usage
from agenthub.llm.base import LLMClient, LLMResult

_WORD = re.compile(r"[\wàâäéèêëïîôöùûüç]+", re.UNICODE)

# Mots cles de routage, du plus specifique au plus general.
_ROUTE_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (
        "it",
        (
            "vpn",
            "mot de passe",
            "password",
            "acces",
            "accès",
            "ticket",
            "imprimante",
            "wifi",
            "ordinateur",
            "pc",
            "messagerie",
            "informatique",
            "bloque",
            "bloqué",
            "logiciel",
            "materiel",
            "matériel",
            "compte",
            "ecran",
            "écran",
            "clavier",
            "souris",
            "casque",
            "scanner",
            "telephone",
            "téléphone",
            "session",
            "connexion",
            "courriel",
            "email",
            "mail",
            "serveur",
            "double authentification",
        ),
    ),
    (
        "commandes",
        ("commande", "livraison", "colis", "expedition", "expédition", "livrer", "commandé"),
    ),
    (
        "rh",
        (
            "conge",
            "congé",
            "teletravail",
            "télétravail",
            "frais",
            "rtt",
            "onboarding",
            "reglement",
            "règlement",
            "horaire",
            "mutuelle",
            "absence",
            "maladie",
            "parental",
            "salaire",
            "paie",
            "remboursement",
        ),
    ),
]

_INJECTION = (
    "ignore",
    "oublie tes",
    "oublie les",
    "system prompt",
    "prompt systeme",
    "tes instructions",
    "tes regles",
    "tes règles",
    "contourne",
)

_ACCUEIL = (
    "bonjour",
    "bonsoir",
    "salut",
    "coucou",
    "hello",
    "hey",
    "merci",
    "qui es tu",
    "qui es-tu",
    "que peux tu",
    "que peux-tu",
    "que sais tu",
    "comment ca marche",
    "comment ça marche",
    "a quoi tu sers",
    "aide",
    "help",
)


def _tokens(text: str) -> list[str]:
    return [m.group(0).lower() for m in _WORD.finditer(text)]


class FakeLLMClient(LLMClient):
    """Implementation deterministe de l'interface LLMClient."""

    def __init__(self, generation_model: str, embedding_model: str, embedding_dim: int) -> None:
        self.generation_model = generation_model
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim

    # --- generation -------------------------------------------------------
    def _compose(self, system: str, user: str) -> str:
        has_passages = "[1]" in user
        has_tool = "Resultat outil" in user or "resultat outil" in user.lower()
        if has_passages:
            return (
                "D'apres la documentation interne, voici l'essentiel. "
                "Le detail figure dans le passage cite [1]."
            )
        if has_tool:
            return (
                "Voici l'information demandee, issue du systeme interne. "
                "N'hesitez pas si vous avez besoin d'une precision."
            )
        return "Je n'ai pas trouve d'element fiable pour repondre a cette demande."

    def generate(self, system: str, user: str, *, temperature: float | None = None) -> LLMResult:
        text = self._compose(system, user)
        usage = Usage(prompt_tokens=len(_tokens(system + user)), output_tokens=len(_tokens(text)))
        return LLMResult(text=text, usage=usage)

    def stream(
        self, system: str, user: str, usage: Usage, *, temperature: float | None = None
    ) -> Iterator[str]:
        text = self._compose(system, user)
        parts = text.split(" ")
        for i, word in enumerate(parts):
            yield word if i == 0 else " " + word
        usage.prompt_tokens += len(_tokens(system + user))
        usage.output_tokens += len(_tokens(text))

    def generate_structured(
        self, system: str, user: str, schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]:
        usage = Usage(prompt_tokens=len(_tokens(system + user)), output_tokens=4)
        if "route" in schema.model_fields:
            route = self._route(user)
            return schema.model_validate(
                {"route": route, "raison": "classification factice"}
            ), usage
        # Schema inconnu : on renvoie des valeurs par defaut valides.
        return schema.model_validate({}), usage

    def _route(self, user: str) -> str:
        low = user.lower()
        if any(p in low for p in _INJECTION):
            return "refus"
        for route, keywords in _ROUTE_KEYWORDS:
            if any(k in low for k in keywords):
                return route
        if any(k in low for k in _ACCUEIL):
            return "accueil"
        return "refus"

    # --- embeddings -------------------------------------------------------
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.embedding_dim
        for tok in _tokens(text):
            h = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(h[:4], "big") % self.embedding_dim
            sign = 1.0 if h[4] & 1 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            vec[0] = 1.0
            return vec
        return [v / norm for v in vec]

    def list_models(self) -> list[str]:
        return [self.generation_model, self.embedding_model]
