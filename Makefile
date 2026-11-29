# AgentHub : commandes de developpement.
# Tout passe par uv. La base PostgreSQL tourne via docker compose.

UV ?= uv
COMPOSE ?= docker compose

.DEFAULT_GOAL := help
.PHONY: help setup db-up db-down dev test test-int lint format typecheck \
        secrets index seed eval eval-smoke e2e e2e-install docker models clean

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: ## Installe les dependances et prepare la base
	$(UV) sync
	$(COMPOSE) up -d db
	$(UV) run python -m agenthub.db.wait
	@echo "Pret. Copiez .env.example en .env si ce n'est pas fait."

db-up: ## Demarre PostgreSQL + pgvector
	$(COMPOSE) up -d db
	$(UV) run python -m agenthub.db.wait

db-down: ## Arrete PostgreSQL
	$(COMPOSE) down

dev: ## Lance l'API et l'interface sur le port 8000
	$(UV) run uvicorn agenthub.main:app --host 0.0.0.0 --port 8000 --reload

test: ## Tests unitaires (modele factice, sans reseau)
	$(UV) run pytest -m "not integration and not e2e and not live_llm"

test-int: ## Tests d'integration (base de test requise)
	$(UV) run pytest -m "integration"

lint: ## ruff + mypy
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy src evals

format: ## Reformate le code
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

typecheck: ## Verification de types seule
	$(UV) run mypy src evals

secrets: ## Analyse de secrets dans le depot
	$(UV) run detect-secrets scan --baseline .secrets.baseline

seed: ## Charge les donnees fictives du SI
	$(UV) run python -m agenthub.scripts.seed

index: ## Indexe les documents RH dans pgvector
	$(UV) run python -m agenthub.scripts.index

models: ## Liste les modeles Gemini reels disponibles avec la cle
	$(UV) run python -m agenthub.scripts.list_models

eval: ## Evaluation complete (60 cas), ecrit evals/reports/latest.md
	$(UV) run python -m evals.run_eval --all

eval-smoke: ## Evaluation rapide (15 cas)
	$(UV) run python -m evals.run_eval --smoke

e2e-install: ## Installe les navigateurs Playwright
	$(UV) run playwright install --with-deps chromium

e2e: ## Tests de navigateur Playwright
	$(UV) run pytest -m "e2e"

docker: ## Construit l'image Docker de l'application
	docker build -t agenthub:latest .

clean: ## Supprime les caches
	rm -rf .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
