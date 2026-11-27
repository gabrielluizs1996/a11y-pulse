.PHONY: help up down restart logs api-install api-dev web-dev api-check web-check check api-test web-test web-build e2e migrate

help:
	@echo "Alvos disponíveis:"
	@echo "  up           Sobe Postgres, Redis, API, worker e web"
	@echo "  down         Encerra os serviços (preserva os volumes)"
	@echo "  logs         Acompanha os logs do Compose"
	@echo "  api-install  Sincroniza as dependências Python"
	@echo "  api-dev      Inicia a API com reload no host"
	@echo "  web-dev      Inicia o Next.js com hot reload no host"
	@echo "  api-check    Lint, formatação, tipos e testes do backend"
	@echo "  web-check    Lint, formatação, tipos e testes do frontend"
	@echo "  check        Executa api-check e web-check"
	@echo "  web-build    Gera o build de produção do Next.js"
	@echo "  e2e          Executa Playwright (requer API no Compose)"
	@echo "  migrate      Aplica migrações Alembic"

up:
	docker compose up -d

down:
	docker compose down

restart: down up

logs:
	docker compose logs -f

api-install:
	uv sync --project apps/api

api-dev:
	uv run --project apps/api uvicorn a11ypulse.main:app --reload --host 0.0.0.0 --port 8000

web-dev:
	pnpm dev

api-check:
	cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run python -m pyright && uv run pytest

web-check:
	pnpm lint && pnpm format:check && pnpm typecheck && pnpm test

check: api-check web-check

api-test:
	cd apps/api && uv run pytest

web-test:
	pnpm --filter @a11ypulse/web test

web-build:
	pnpm build

e2e:
	pnpm test:e2e

migrate:
	cd apps/api && uv run alembic upgrade head
