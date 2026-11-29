"""Tests d'integration sur PostgreSQL reel (marques integration).

Ils construisent leur propre schema, donnees et index, et se sautent proprement
si aucune base n'est joignable.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest

from agenthub.assembly import AppContext, build_context
from agenthub.config import AppConfig, Settings, load_app_config
from agenthub.db.wait import wait_for_db
from agenthub.domain import UserContext
from agenthub.graph.engine import Engine

pytestmark = pytest.mark.integration

_DB = "postgresql://agenthub:agenthub@localhost:5432/agenthub"


@pytest.fixture(scope="module")
def pg_context() -> Iterator[AppContext]:
    if not wait_for_db(_DB, timeout_s=5):
        pytest.skip("PostgreSQL indisponible")
    settings = Settings(gemini_api_key="", llm_mode="fake", backend="postgres", database_url=_DB)
    config: AppConfig = load_app_config("config/config.yaml")

    from agenthub.assembly import DOCS_ROOT
    from agenthub.db.engine import make_pool
    from agenthub.db.schema import create_schema
    from agenthub.llm.factory import build_llm
    from agenthub.rag.index import index_all
    from agenthub.rag.pg_store import PgDocumentStore
    from agenthub.scripts import seed

    create_schema(_DB, config.llm.embedding_dim)
    seed.seed(_DB)
    llm = build_llm(settings, config)
    pool = make_pool(_DB, with_vector=True)
    index_all(llm, PgDocumentStore(pool), DOCS_ROOT, config.rag)
    pool.close()

    ctx = build_context(settings, config)
    yield ctx
    ctx.close()


def test_rag_sur_pgvector(pg_context: AppContext) -> None:
    eng = Engine(pg_context.graph)
    user = UserContext(user_id="emp-014", nom="Lucie Moreau", role="employe")
    r = eng.run(user, "combien de jours de teletravail par semaine", f"it-rh-{uuid.uuid4()}")
    assert r.route == "rh"
    assert r.sources


def test_validation_humaine_persistee(pg_context: AppContext) -> None:
    eng = Engine(pg_context.graph)
    user = UserContext(user_id="it-001", nom="Sophie Nguyen", role="it_admin")
    thread = f"it-ticket-{uuid.uuid4()}"
    r = eng.run(user, "mon vpn ne fonctionne plus, je suis bloque", thread)
    assert r.pending_approval is not None
    events = list(eng.resume_turn({"approved": True}, thread))
    tools = [e for e in events if e.get("type") == "tool"]
    assert tools and "TK-" in tools[0]["value"]["resume"]


def test_commande_lecture_sav(pg_context: AppContext) -> None:
    eng = Engine(pg_context.graph)
    user = UserContext(user_id="sav-002", nom="Karim Benali", role="sav")
    r = eng.run(user, "ou en est la commande 4521", f"it-cmd-{uuid.uuid4()}")
    assert r.route == "commandes"
    assert [t.nom for t in r.tool_log] == ["statut_commande"]
