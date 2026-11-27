# A11yPulse API

API HTTP do monorepo A11yPulse. Expõe `GET /health`, logging estruturado, correlação de requisições e o módulo `projects` em `/api/v1/projects`.

## Módulo `projects`

A arquitetura segue quatro camadas, sem dependências invertidas:

| Camada | Conteúdo |
| --- | --- |
| `src/a11ypulse/domain/projects` | entidades, value objects, `UrlEnvironment` e regras puras (nome, duplicidade, URL) |
| `src/a11ypulse/application/projects` | porta `ProjectRepository`, DTOs de entrada e casos de uso |
| `src/a11ypulse/infrastructure/projects` | models SQLAlchemy, conversão entidade ↔ linha e implementação da porta |
| `src/a11ypulse/presentation/projects` | schemas Pydantic, `get_session`/`get_repository` e router versionado |

Contrato:

| Método | Rota | Sucesso |
| --- | --- | --- |
| `POST` | `/api/v1/projects` | `201` com o projeto criado |
| `GET` | `/api/v1/projects` | `200` com a lista ordenada por nome |
| `GET` | `/api/v1/projects/{id}` | `200` / `404` |
| `PATCH` | `/api/v1/projects/{id}` | `200` / `404` / `409` |
| `POST` | `/api/v1/projects/{id}/deactivate` | `204` / `404` |

Erros de domínio viram `400`, conflitos de nome/URL viram `409` e ausência vira `404`. Não há `DELETE` físico: inativação preserva o histórico. A URL monitorada é validada e canonizada no domínio, sem DNS ou I/O; a revalidação antes de qualquer fetch fica para as Etapas 2–3 ([ADR 0010](../../docs/decisions/0010-politica-url-ssrf.md)). O prefixo `/api/v1` está registrado na [ADR 0009](../../docs/decisions/0009-versionamento-e-prefixo-api.md).

## Banco e migrações

```powershell
cd apps/api
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic current
```

`0001_baseline` é vazia e não deve ser editada; `0002_projects` cria `projects`, `applications` e `monitored_urls`. As migrações usam `DATABASE_URL` via `get_settings()`. No Docker Compose, o container da API executa `alembic upgrade head` antes do `uvicorn`.

## Qualidade

```powershell
uv run ruff check .
uv run ruff format --check .
uv run python -m pyright
uv run pytest
uv run bandit -r src -c pyproject.toml -q
uv run pip-audit --skip-editable --progress-spinner off
```

No Windows, `uv run pyright` pode ser bloqueado por política de Controle de Aplicativo; `uv run python -m pyright` é equivalente e usado por `scripts/check.ps1`.

Os comandos de execução e o contexto do produto estão no [README da raiz](../../README.md).
