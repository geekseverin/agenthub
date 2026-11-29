# Image applicative AgentHub : API et interface dans un seul conteneur.
# Etape 1 : installation des dependances figees avec uv.
FROM python:3.12-slim AS build

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Les dependances changent moins souvent que le code : couche mise en cache.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Code et ressources.
COPY README.md ./
COPY src ./src
COPY config ./config
COPY data ./data
COPY web ./web
RUN uv sync --frozen --no-dev

# Etape 2 : image d'execution minimale.
FROM python:3.12-slim AS runtime

RUN useradd --create-home --uid 10001 app
WORKDIR /app

COPY --from=build --chown=app:app /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    AGENTHUB_CONFIG=config/config.yaml

USER app
EXPOSE 8000

# Controle de sante pour l'hebergeur.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

CMD ["uvicorn", "agenthub.main:app", "--host", "0.0.0.0", "--port", "8000"]
