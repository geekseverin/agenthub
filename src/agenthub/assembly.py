"""Racine de composition : assemble modele, donnees, outils et graphe."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from agenthub.config import AppConfig, AssistantConfig, Settings, load_assistants
from agenthub.db.repo import InMemorySiRepository, PgSiRepository, SiRepository
from agenthub.graph.build import build_graph
from agenthub.llm.base import LLMClient
from agenthub.llm.factory import build_llm
from agenthub.logging_setup import get_logger
from agenthub.rag.retrieve import Retriever
from agenthub.rag.store import DocumentStore, InMemoryDocumentStore
from agenthub.tools.business import build_registry
from agenthub.tools.registry import ToolRegistry

log = get_logger("assembly")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSISTANTS_DIR = PROJECT_ROOT / "config" / "assistants"
ROUTER_PROMPT = PROJECT_ROOT / "config" / "prompts" / "router.md"
DOCS_ROOT = PROJECT_ROOT / "data" / "docs"


@dataclass
class AppContext:
    """Objets partages de l'application, construits une fois au demarrage."""

    settings: Settings
    config: AppConfig
    assistants: dict[str, AssistantConfig]
    llm: LLMClient
    store: DocumentStore
    repo: SiRepository
    registry: ToolRegistry
    graph: Any
    _closers: list[Any]

    def close(self) -> None:
        for closer in self._closers:
            try:
                closer()
            except Exception as exc:
                log.warning("close_failed", error=str(exc))


def _load_prompts(assistants: dict[str, AssistantConfig]) -> dict[str, str]:
    prompts = {"router": ROUTER_PROMPT.read_text(encoding="utf-8").strip()}
    for nom, cfg in assistants.items():
        prompts[nom] = cfg.prompt_text(PROJECT_ROOT)
    return prompts


def _retrievers(
    assistants: dict[str, AssistantConfig],
    llm: LLMClient,
    store: DocumentStore,
    threshold: float,
    top_k: int,
) -> dict[str, Retriever]:
    retriever = Retriever(llm, store, top_k=top_k, threshold=threshold)
    return {nom: retriever for nom, cfg in assistants.items() if cfg.base_documents}


def build_context(settings: Settings, config: AppConfig, *, cache_llm: bool = False) -> AppContext:
    """Construit le contexte applicatif selon le backend et le mode modele."""
    assistants = load_assistants(ASSISTANTS_DIR)
    llm = build_llm(settings, config, cache=cache_llm)
    registry = build_registry()
    prompts = _load_prompts(assistants)
    threshold = (
        config.rag.fake_relevance_threshold
        if settings.is_fake(config.llm.provider)
        else config.rag.relevance_threshold
    )
    closers: list[Any] = []

    from agenthub.graph.serde import make_serde

    serde = make_serde()

    if settings.backend == "memory":
        store: DocumentStore = InMemoryDocumentStore()
        repo: SiRepository = _seeded_memory_repo()
        _index_memory(llm, store, config)
        from langgraph.checkpoint.memory import InMemorySaver

        checkpointer: Any = InMemorySaver(serde=serde)
    else:
        from agenthub.db.engine import make_pool
        from agenthub.db.schema import create_schema, get_index_meta
        from agenthub.rag.pg_store import PgDocumentStore

        create_schema(settings.database_url, config.llm.embedding_dim)
        _verifier_index(settings.database_url, config, get_index_meta)
        vector_pool = make_pool(settings.database_url, with_vector=True)
        repo_pool = make_pool(settings.database_url)
        cp_pool = make_pool(settings.database_url, autocommit=True)
        closers += [vector_pool.close, repo_pool.close, cp_pool.close]
        store = PgDocumentStore(vector_pool)
        repo = PgSiRepository(repo_pool)

        from langgraph.checkpoint.postgres import PostgresSaver

        saver = PostgresSaver(cast(Any, cp_pool), serde=serde)
        saver.setup()
        checkpointer = saver

    retrievers = _retrievers(assistants, llm, store, threshold, config.rag.top_k)
    graph = build_graph(
        llm=llm,
        assistants=assistants,
        prompts=prompts,
        retrievers=retrievers,
        registry=registry,
        repo=repo,
        max_chars=config.guards.max_message_chars,
        checkpointer=checkpointer,
    )
    log.info(
        "contexte_pret",
        backend=settings.backend,
        provider=config.llm.provider,
        fake=settings.is_fake(config.llm.provider),
    )
    return AppContext(
        settings=settings,
        config=config,
        assistants=assistants,
        llm=llm,
        store=store,
        repo=repo,
        registry=registry,
        graph=graph,
        _closers=closers,
    )


def _verifier_index(
    database_url: str, config: AppConfig, get_meta: Callable[[str], dict[str, str]]
) -> None:
    """Alerte si l'index a ete construit avec un autre modele d'embeddings que celui
    configure : les vecteurs seraient incoherents et la recherche ne trouverait rien."""
    meta = get_meta(database_url)
    stocke = meta.get("embedding_model")
    attendu = config.llm.embedding_model
    if stocke is None:
        log.warning(
            "index_absent",
            message="Aucun index trouve. Lancez 'make index' avant d'utiliser l'application.",
        )
    elif stocke != attendu:
        log.warning(
            "index_perime",
            modele_index=stocke,
            modele_configure=attendu,
            message="L'index a ete construit avec un autre modele d'embeddings. "
            "La recherche documentaire sera incoherente. Relancez 'make index'.",
        )


def _seeded_memory_repo() -> InMemorySiRepository:
    from agenthub.scripts import seed_data

    return InMemorySiRepository(
        employees=seed_data.employees(),
        orders=seed_data.orders(),
        tickets=seed_data.tickets(),
    )


def _index_memory(llm: LLMClient, store: DocumentStore, config: AppConfig) -> None:
    from agenthub.rag.index import index_all

    index_all(llm, store, DOCS_ROOT, config.rag)
