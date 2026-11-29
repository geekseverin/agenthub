"""Fixtures communes : contexte en memoire avec modele factice, sans reseau."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from agenthub.assembly import AppContext, build_context
from agenthub.config import AppConfig, Settings, load_app_config
from agenthub.domain import UserContext
from agenthub.graph.engine import Engine


@pytest.fixture(scope="session")
def config() -> AppConfig:
    return load_app_config("config/config.yaml")


@pytest.fixture
def settings() -> Settings:
    return Settings(
        gemini_api_key="",
        llm_mode="fake",
        backend="memory",
        database_url="postgresql://unused",
    )


@pytest.fixture
def app_context(settings: Settings, config: AppConfig) -> Iterator[AppContext]:
    ctx = build_context(settings, config)
    yield ctx
    ctx.close()


@pytest.fixture
def engine(app_context: AppContext) -> Engine:
    return Engine(app_context.graph)


@pytest.fixture
def employe() -> UserContext:
    return UserContext(user_id="emp-014", nom="Lucie Moreau", role="employe")


@pytest.fixture
def sav() -> UserContext:
    return UserContext(user_id="sav-002", nom="Karim Benali", role="sav")


@pytest.fixture
def it_admin() -> UserContext:
    return UserContext(user_id="it-001", nom="Sophie Nguyen", role="it_admin")
