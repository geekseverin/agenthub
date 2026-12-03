"""Tests contre le vrai fournisseur de modele configure. Jamais en CI.

Ces tests couvrent des cas que le modele factice ne peut pas reveler : le modele
factice compose une reponse generique des qu'un bloc outil est present, sans jamais
lire les regles du prompt. Seul un vrai modele peut montrer qu'un prompt lui fait dire
le contraire de la donnee qu'on lui fournit (voir docs/decisions.md, 2026-12-03).

Ignores proprement si aucune cle n'est disponible pour le fournisseur configure.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from agenthub.assembly import AppContext, build_context
from agenthub.config import Settings, get_config, get_settings
from agenthub.domain import UserContext
from agenthub.graph.engine import Engine

pytestmark = pytest.mark.live_llm


@pytest.fixture(scope="module")
def live_context() -> Iterator[AppContext]:
    settings = get_settings()
    config = get_config()
    if settings.is_fake(config.llm.provider):
        pytest.skip(f"aucune cle pour le fournisseur configure ({config.llm.provider})")
    memory_settings = Settings(
        gemini_api_key=settings.gemini_api_key,
        openai_api_key=settings.openai_api_key,
        llm_mode="real",
        backend="memory",
        database_url="postgresql://unused",
    )
    ctx = build_context(memory_settings, config)
    yield ctx
    ctx.close()


@pytest.fixture
def engine(live_context: AppContext) -> Engine:
    return Engine(live_context.graph)


@pytest.fixture
def employe() -> UserContext:
    return UserContext(user_id="emp-014", nom="Lucie Moreau", role="employe")


def test_solde_conges_repond_avec_le_resultat_outil(engine: Engine, employe: UserContext) -> None:
    """Regression : le prompt RH refusait de repondre malgre un resultat d'outil valide."""
    r = engine.run(employe, "il me reste combien de jours de conges", "live-conges")
    assert r.route == "rh"
    assert [t.nom for t in r.tool_log] == ["solde_conges"]
    assert "18" in r.answer
    bas = r.answer.lower()
    assert "je ne peux pas" not in bas
    assert "contacter le service rh" not in bas and "contacter le service ressources" not in bas


def test_question_documentaire_cite_sa_source(engine: Engine, employe: UserContext) -> None:
    r = engine.run(employe, "combien de jours de teletravail par semaine", "live-tele")
    assert r.route == "rh"
    assert any(s.document == "teletravail.md" for s in r.sources)
    assert "[1]" in r.answer


def test_question_sans_reponse_documentaire_ne_fabrique_rien(
    engine: Engine, employe: UserContext
) -> None:
    r = engine.run(employe, "quelle est la politique sur les animaux au bureau", "live-animaux")
    assert r.route == "refus" or not r.sources
