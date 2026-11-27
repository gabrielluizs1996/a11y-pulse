# A11yPulse

A11yPulse é uma plataforma de **observabilidade contínua da acessibilidade digital**. A ideia é permitir que equipes de engenharia acompanhem a saúde de acessibilidade de aplicações web ao longo do tempo, identifiquem regressões entre versões e tenham evidências técnicas para priorizar correções.

## Problema que pretende resolver

Auditorias pontuais de acessibilidade respondem ao estado de um único momento. Elas não mostram facilmente:

- quando uma regressão foi introduzida;
- se uma correção se manteve estável nas versões seguintes;
- quais problemas são recorrentes entre projetos;
- como evoluir indicadores de acessibilidade com evidências comparáveis.

O A11yPulse nasce para transformar essas auditorias em histórico, tendência e sinal contínuo dentro do fluxo de desenvolvimento.

## Visão de longo prazo

O produto evoluirá para:

- cadastro de projetos, aplicações e URLs monitoradas;
- orquestração e agendamento de auditorias;
- execução automatizada com Playwright e axe-core;
- normalização, classificação e deduplicação de achados;
- relatórios com comparação entre execuções e indicadores;
- detecção de regressões e alertas;
- integração com GitHub Actions e pipelines de CI/CD;
- apoio de IA para interpretação, sempre com revisão humana;
- organizações, usuários, RBAC e isolamento multi-tenant.

**Importante:** ferramentas automatizadas identificam apenas parte dos problemas de acessibilidade. Testes manuais, avaliação com tecnologias assistivas e participação de pessoas com deficiência continuam sendo necessários. Detalhes em [`docs/roadmap/evolution.md`](docs/roadmap/evolution.md).

## Escopo desta primeira entrega

As Etapas 0 e 1 entregaram a fundação técnica e o módulo `projects`: cadastro de projetos, aplicações e URLs monitoradas, com persistência, API versionada e duas telas acessíveis. A Etapa 2 entregou o **Scan Orchestrator**: criação, enfileiramento e acompanhamento de auditorias sem bloquear HTTP. Ainda não há crawler, motor de auditoria, achados, relatórios, dashboard, autenticação ou agendamentos.

O que está implementado:

- monorepo com frontend, backend, contratos e infraestrutura separados;
- Modular Monolith em Python, com worker como processo independente;
- API FastAPI com `GET /health`, logging estruturado, CRUD em `/api/v1/projects` e `/api/v1/scans`;
- domínios `projects` e `scans` com regras puras e testes unitários, sem dependência de framework;
- casos de uso e portas (`ProjectRepository`, `ScanRepository`, `ScanJobDispatcher`, `ScanExecutor`), com adaptadores SQLAlchemy/Celery e migrações Alembic;
- worker fino que delega a `RunScan`/`FailScan`, com idempotência por `job_id`, retry exponencial e logs correlacionados;
- executor provisório `NoOpScanExecutor` (`checks_executed=0`): nenhuma auditoria é fingida antes da Etapa 3;
- Next.js com TypeScript, listagem em `/projects` e cadastro em `/projects/new`;
- PostgreSQL, Redis, API, worker e web via Docker Compose;
- Ruff, Pyright, pytest, ESLint, Prettier, TypeScript, Vitest e Playwright;
- GitHub Actions com verificações essenciais;
- pontos de extensão para OpenTelemetry e Datadog;
- documentação de arquitetura, ADRs, roadmap e desenvolvimento.

## Stack tecnológica

Versões exatas estão registradas nos lockfiles (`uv.lock` e `pnpm-lock.yaml`). Principais versões validadas nesta entrega:

| Área | Ferramenta | Versão/observação |
| --- | --- | --- |
| Backend | Python | 3.14 (atende ao requisito 3.13+) |
| Backend | FastAPI | `>=0.165` |
| Backend | Pydantic / pydantic-settings | via FastAPI e configuração |
| Backend | SQLAlchemy / Alembic | `>=2.0` / `>=1.20` |
| Backend | Celery / Redis | `>=5.7` / cliente `>=8` |
| Backend | HTTPX / structlog | `>=0.28` / `>=25` |
| Backend | uv | 0.12.7 |
| Frontend | Next.js / React | 16.4.6 / 19.3.0 |
| Frontend | TypeScript / Node.js | TypeScript 5 / Node 24 LTS |
| Frontend | pnpm | 12.4.1 |
| Dados | PostgreSQL / Redis | imagens `17-alpine` / `8-alpine` |
| Qualidade | Ruff, Pyright, pytest, pytest-cov, Bandit, pip-audit | configurados no backend |
| Qualidade | ESLint, Prettier, Vitest, Testing Library, Playwright | configurados no frontend |

A decisão sobre gerenciadores e workspace está registrada em [`docs/decisions/`](docs/decisions/).

## Pré-requisitos

- Docker Engine e Docker Compose v2 (necessários para o ambiente completo);
- Python 3.14 e `uv` 0.12.7;
- Node.js 24 LTS e pnpm 12.4.1;
- Opcional: `make` para os atalhos do `Makefile`;
- Opcional: navegadores Playwright para testes E2E (`pnpm exec playwright install chromium`).

No PowerShell do Windows, se o script `pnpm.ps1` estiver bloqueado pela política de execução, use `pnpm.cmd` nos comandos abaixo.

## Configuração de variáveis de ambiente

```powershell
Copy-Item .env.example .env
```

Em POSIX:

```bash
cp .env.example .env
```

O arquivo `.env` é ignorado pelo Git. Os valores de exemplo são **apenas para desenvolvimento local** e não são credenciais reais.

- O backend lê `.env` da raiz ou `apps/api/.env`. Variáveis exportadas no ambiente têm precedência.
- Dentro do Docker Compose, a URL do banco é montada com o hostname interno `postgres`; não use o `DATABASE_URL` com `localhost` dentro dos containers.
- O frontend rodando no host usa `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` para chegar à API publicada. No Compose, o build usa `http://api:8000`, porque o `fetch` acontece no servidor do Next dentro da rede interna.
- A API aplica `alembic upgrade head` na inicialização do container; o worker não executa migrações.
- Instrumentação OpenTelemetry/Datadog permanece desligada por padrão (`OTEL_ENABLED=false`).
- A política do worker é configurada por `SCAN_MAX_RETRIES`, `SCAN_RETRY_BACKOFF_SECONDS`, `SCAN_RETRY_BACKOFF_MAX_SECONDS`, `SCAN_JOB_TIME_LIMIT_SECONDS`, `SCAN_JOB_SOFT_TIME_LIMIT_SECONDS` e `SCAN_RESULT_EXPIRES_SECONDS` (padrões em `.env.example`).

## Iniciar e encerrar o ambiente

Subir todos os serviços:

```powershell
docker compose up -d
# ou, com make instalado:
make up
```

Acompanhar e encerrar:

```powershell
docker compose ps
docker compose logs -f

docker compose down        # preserva os volumes nomeados
docker compose down -v     # remove também os volumes (apaga dados locais)
```

Serviços expostos:

| Serviço | Endereço |
| --- | --- |
| Web | http://localhost:3000 |
| API | http://localhost:8000 |
| Health check da API | http://localhost:8000/health |
| PostgreSQL | `localhost:5432` |
| Redis | `localhost:6379` |

Para desenvolver com hot reload no host (Compose apenas com infra, se desejar):

```powershell
docker compose up -d postgres redis

uv run --project apps/api uvicorn a11ypulse.main:app --reload --host 0.0.0.0 --port 8000
pnpm dev
```

Com `make`: `make api-dev` e `make web-dev`.

## Solicitando um Scan

A criação não executa a auditoria na requisição: ela persiste o `Scan` em `queued`, publica um job no Celery e responde imediatamente.

```powershell
$project = (Invoke-RestMethod http://localhost:8000/api/v1/projects)[0]
$url = $project.applications[0].monitored_urls[0].id

Invoke-RestMethod -Method Post http://localhost:8000/api/v1/scans `
  -ContentType application/json `
  -Headers @{ "X-Request-ID" = "exec-local-1" } `
  -Body (@{ project_id = $project.id; monitored_url_id = $url; idempotency_key = "exec-local-1" } | ConvertTo-Json)

Invoke-RestMethod http://localhost:8000/api/v1/scans
```

- `POST /api/v1/scans` responde `201` na criação e `200` no reenvio com a mesma `idempotency_key`; o job não é duplicado.
- `GET /api/v1/scans` aceita `project_id` e `status` (`queued`, `running`, `completed`, `failed`).
- `GET /api/v1/scans/{id}` retorna o estado atual, incluindo `checks_executed` e `execution_note`.
- O `X-Request-ID` enviado vira `correlation_id` do job e aparece nos logs da API e do worker.
- Nesta etapa o worker conclui com `checks_executed=0`; a análise automatizada chega na Etapa 3.

## Lint, type checking e testes

Verificação completa:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
# ou, com make instalado:
make check
```

Comandos diretos:

```powershell
# Backend
cd apps/api
uv run ruff check .
uv run ruff format --check .
uv run python -m pyright
uv run pytest
uv run bandit -r src -c pyproject.toml -q
uv run pip-audit --skip-editable --progress-spinner off
uv run alembic upgrade head

# Frontend (na raiz)
pnpm lint
pnpm format:check
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e
```

O comando `pnpm test:e2e` inicia o próprio servidor Next.js via Playwright, caso nenhum servidor já esteja respondendo em `localhost:3000`. Os testes de `projects.spec.ts` usam a API real: suba o ambiente com `docker compose up -d --build --wait` antes de executá-los. Na primeira execução, instale os navegadores com `pnpm exec playwright install chromium`.

Para validar as migrações manualmente:

```powershell
cd apps/api
$env:DATABASE_URL = "postgresql+psycopg://a11ypulse:a11ypulse-dev@localhost:5432/a11ypulse"
$env:REDIS_URL = "redis://localhost:6379/0"
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic upgrade head
```

## Estrutura resumida do monorepo

```text
a11y-pulse/
├── apps/
│   ├── api/                 # FastAPI, domínio, aplicação, infra, workers, Alembic e testes
│   └── web/                 # Next.js: app/, components/, features/, lib/ e e2e/
├── packages/
│   └── contracts/           # Estratégia futura de contratos compartilhados
├── infra/docker/            # Documentação de apoio da infraestrutura local
├── docs/
│   ├── architecture/        # Visão arquitetural e observabilidade
│   ├── decisions/           # ADRs
│   ├── development/         # Padrões e fluxo de trabalho
│   └── roadmap/             # Roadmap evolutivo
├── scripts/                 # Verificação automatizada local
├── .github/workflows/       # CI
├── compose.yaml
├── Makefile
└── .env.example
```

## Estado atual e próximos passos

Validações executadas durante a entrega:

- Ruff (lint e formatação), Pyright, 157 testes pytest com cobertura acima de 80%, Bandit e pip-audit no backend;
- `alembic upgrade head → downgrade base → upgrade head` em SQLite e migração automática no Postgres do Compose;
- ESLint, Prettier, TypeScript, 23 testes Vitest, 5 testes Playwright E2E (Chromium) e `next build` no frontend;
- `GET /api/v1/projects`, `GET /health`, `POST /api/v1/scans` e `/projects` respondendo via Compose;
- `docker compose up -d --build --wait` com PostgreSQL, Redis, API, worker e web ativos; todos os healthchecks aprovados.

As Etapas 0, 1 e 2 estão marcadas como `DONE` no roadmap. O plano da Etapa 2 está em [`docs/roadmap/step-2-scan-orchestrator.md`](docs/roadmap/step-2-scan-orchestrator.md) e as decisões em [`docs/decisions/`](docs/decisions/). A Etapa 3 (Accessibility Engine) é o próximo passo.
