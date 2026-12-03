"""Application FastAPI : API et interface servies ensemble."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from agenthub.api.auth import RateLimiter
from agenthub.api.routes import router
from agenthub.assembly import PROJECT_ROOT, build_context
from agenthub.bootstrap import bootstrap_if_needed
from agenthub.config import get_config, get_settings
from agenthub.graph.engine import Engine
from agenthub.logging_setup import configure_logging, get_logger
from agenthub.observability.tracing import init_tracing

log = get_logger("main")
WEB_DIR = PROJECT_ROOT / "web"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    config = get_config()
    configure_logging(settings.log_level)
    init_tracing(settings.mlflow_tracking_uri)
    bootstrap_if_needed(settings, config)
    context = build_context(settings, config)
    app.state.context = context
    app.state.engine = Engine(context.graph)
    app.state.rate_limiter = RateLimiter(config.security.rate_limit_per_minute)
    log.info("application_prete", backend=settings.backend)
    try:
        yield
    finally:
        context.close()


def create_app() -> FastAPI:
    app = FastAPI(title="AgentHub", version="0.1.0", lifespan=lifespan)
    app.include_router(router)
    if WEB_DIR.exists():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
    return app


app = create_app()
