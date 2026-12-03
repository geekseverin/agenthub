"""Indexe les documents dans pgvector. Lancable : python -m agenthub.scripts.index"""

from __future__ import annotations

from agenthub.assembly import DOCS_ROOT
from agenthub.config import get_config, get_settings
from agenthub.db.engine import make_pool
from agenthub.db.schema import create_schema, set_index_meta
from agenthub.llm.factory import build_llm
from agenthub.logging_setup import configure_logging, get_logger
from agenthub.rag.index import index_all
from agenthub.rag.pg_store import PgDocumentStore

log = get_logger("scripts.index")


def main() -> int:
    settings = get_settings()
    config = get_config()
    configure_logging(settings.log_level)

    create_schema(settings.database_url, config.llm.embedding_dim)
    llm = build_llm(settings, config)
    pool = make_pool(settings.database_url, with_vector=True)
    try:
        store = PgDocumentStore(pool)
        total = index_all(llm, store, DOCS_ROOT, config.rag)
    finally:
        pool.close()
    set_index_meta(settings.database_url, config.llm.embedding_model, config.llm.embedding_dim)
    log.info("index_termine", collections=total, modele_embeddings=config.llm.embedding_model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
