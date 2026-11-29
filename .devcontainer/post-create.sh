#!/usr/bin/env bash
# Prepare l'environnement au premier demarrage du Codespace.
set -euo pipefail

# Installe uv si absent.
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

# Dependances Python.
uv sync

# Fichier d'environnement local.
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Cree .env a partir de .env.example. La cle Gemini vient du secret Codespaces."
fi

# Base PostgreSQL + pgvector.
docker compose up -d db

echo "Environnement pret. Lancez 'make seed && make index && make dev'."
