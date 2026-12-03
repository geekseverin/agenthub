"""Amorcage de la base en production : seed et index si la base est vide.

Utile pour un hebergeur (Render, etc.) ou l'on ne peut pas lancer `make seed` et
`make index` a la main. Active par la variable d'environnement AGENTHUB_BOOTSTRAP.
Idempotent : ne recharge pas si les donnees sont deja presentes et l'index a jour.
"""

from __future__ import annotations

import psycopg

from agenthub.config import AppConfig, Settings
from agenthub.db.schema import get_index_meta
from agenthub.logging_setup import get_logger

log = get_logger("bootstrap")


def _count(conn_str: str, table: str) -> int:
    with psycopg.connect(conn_str, autocommit=True, connect_timeout=5) as conn:
        row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
    return int(row[0]) if row else 0


def bootstrap_if_needed(settings: Settings, config: AppConfig) -> None:
    """Charge les donnees fictives et indexe les documents si necessaire."""
    if not settings.bootstrap or settings.backend != "postgres":
        return

    url = settings.database_url
    if _count(url, "employees") == 0:
        log.info("bootstrap_seed")
        from agenthub.scripts.seed import seed

        seed(url)

    index_a_jour = (
        get_index_meta(url).get("embedding_model") == config.llm.embedding_model
        and _count(url, "passages") > 0
    )
    if not index_a_jour:
        log.info("bootstrap_index", modele=config.llm.embedding_model)
        from agenthub.assembly import DOCS_ROOT
        from agenthub.db.engine import make_pool
        from agenthub.db.schema import set_index_meta
        from agenthub.llm.factory import build_llm
        from agenthub.rag.index import index_all
        from agenthub.rag.pg_store import PgDocumentStore

        llm = build_llm(settings, config)
        pool = make_pool(url, with_vector=True)
        try:
            index_all(llm, PgDocumentStore(pool), DOCS_ROOT, config.rag)
        finally:
            pool.close()
        set_index_meta(url, config.llm.embedding_model, config.llm.embedding_dim)

    log.info("bootstrap_termine")
