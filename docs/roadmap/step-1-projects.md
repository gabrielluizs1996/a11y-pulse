# Plano de implementação — Etapa 1: Projects

> Plano concluído em 2026-11-26. Os PRs 1–6 da Etapa 1 foram entregues e a etapa está **DONE** em [`evolution.md`](evolution.md). O texto abaixo registra o que foi planejado e o resultado de cada fatia.

## 1. Objetivo

Responder “o que será monitorado?” com um módulo `projects` capaz de cadastrar projetos, aplicações e URLs monitoradas, preservando a arquitetura validada na Etapa 0.

A entrega deve ser a menor vertical slice que prove:

- regras de domínio testadas isoladamente;
- persistência real via Alembic/Postgres;
- CRUD HTTP com contrato estável e erros previsíveis;
- duas rotas web acessíveis: listar projetos e criar projeto;
- nenhum dashboard, crawler, auditoria, agendamento ou autenticação.

## 2. Premissas vindas da Etapa 0

- `apps/api` já tem `Settings`, `create_db_engine`, `check_postgres`, `check_redis`, logging estruturado, correlação e `/health`.
- `alembic/versions/0001_baseline.py` existe, está vazio e não deve ser editado.
- `Base.metadata` ainda não tem modelos de produto; `alembic/env.py` aponta para esse metadata.
- `create_app()` registra apenas `/health`; não existe `APIRouter`, sessão de banco ou injeção de dependência de repositório.
- O CORS da API hoje permite somente `GET`.
- O frontend tem `NEXT_PUBLIC_API_BASE_URL` configurado no Compose/Dockerfile, mas ainda não consome a API.
- CI já cobre Ruff, Pyright, pytest, Bandit, pip-audit, ESLint, Prettier, TypeScript, Vitest e `next build`. Não cobre migrações nem Playwright.

Consequência: a Etapa 1 precisa criar o **primeiro módulo real** e, com ele, as costuras que a fundação deixou deliberadamente vazias. Essas premissas descrevem o ponto de partida; os PRs 2–4 já substituíram o health-check isolado por sessão/DI, routers versionados e CORS para escrita.

## 3. Decisões de desenho

| Decisão | Recomendação | Motivo | Onde registrar |
| --- | --- | --- | --- |
| Prefixo das rotas | `/api/v1/projects`; manter `/health` sem versão | Health check operacional não é contrato de produto; versionar desde agora evita quebra futura no frontend | Novo ADR `0009` + `packages/contracts/README.md` |
| Inativação | `POST /api/v1/projects/{id}/deactivate` | “Inativar” é transição explícita, não exclusão física; evita ambiguidade de `DELETE` | Contrato OpenAPI |
| Identificadores | `UUID` gerado pela aplicação | Estável entre API, banco e futuras integrações; não expõe sequência | Modelo + schemas |
| Enum de ambiente | `UrlEnvironment` com valores estáveis em `str`/varchar + CHECK | Evita ENUM nativo do Postgres e facilita SQLite nos testes e evolução | Domínio + migração |
| Política de URL | Validar no domínio: apenas `http`/`https`, sem userinfo, sem host loopback/privado/link-local/metadata; revalidar antes do fetch nas Etapas 2–3 | SSRF é risco real quando a URL começar a ser buscada | [ADR 0010](../decisions/0010-politica-url-ssrf.md) — implementada no PR 1 |
| Tenancy | Não criar `organization_id` agora | A Etapa 9 adicionará isolamento; coluna prematura sugeriria segurança que ainda não existe | Roadmap/risco documentado |
| Convenção de nomes de constraints | Definir `naming_convention` em `Base.metadata` antes da `0002` | Baseline ainda não cria tabelas; é a última chance barata de padronizar nomes | `infrastructure/database.py` |

Se essas decisões mudarem, atualizar este plano antes de seguir com os PRs abaixo.

## 4. Modelo de dados proposto

```mermaid
erDiagram
    PROJECT ||--o{ APPLICATION : possui
    APPLICATION ||--o{ MONITORED_URL : possui

    PROJECT {
        uuid id PK
        string name UK
        string description
        boolean active
        datetime created_at
        datetime updated_at
    }
    APPLICATION {
        uuid id PK
        uuid project_id FK
        string name
        boolean active
        datetime created_at
        datetime updated_at
    }
    MONITORED_URL {
        uuid id PK
        uuid application_id FK
        string url
        string environment
        boolean active
        datetime created_at
        datetime updated_at
    }
```

Regras mínimas de domínio:

- `name` de projeto e aplicação é obrigatório, normalizado (`strip`) e único no escopo correto.
- Uma `MonitoredUrl` pertence a exatamente uma aplicação e tem ambiente explícito.
- Não pode haver URL duplicada para a mesma aplicação e ambiente.
- URL inválida ou potencialmente interna é rejeitada antes de persistir.
- Inativação preserva histórico; não há `DELETE` físico nesta etapa.

## 5. Sequência de entrega em fatias

### PR 1 — Domínio e regras puras ✅ CONCLUÍDO (2026-11-26)

**Arquivos novos**

- `apps/api/src/a11ypulse/domain/projects/__init__.py`
- `apps/api/src/a11ypulse/domain/projects/entities.py`
- `apps/api/src/a11ypulse/domain/projects/value_objects.py`
- `apps/api/src/a11ypulse/domain/projects/rules.py`
- `apps/api/tests/projects/test_domain.py`

**Conteúdo**

- Entidades `Project`, `Application`, `MonitoredUrl`; enum `UrlEnvironment`.
- Value object `MonitoredUrlValue` com validação de scheme, host, userinfo e faixas de IP.
- Funções puras para normalizar nome, checar duplicidade e aplicar a política de URL.
- `__init__.py` apenas com docstring: sem FastAPI, SQLAlchemy, Celery, Pydantic ou HTTPX.

**Pronto quando:** testes de domínio passam sem banco, sem rede e sem framework.

**Resultado:** 28 testes unitários em `tests/projects/test_domain.py` (45 testes no total do backend, 98,4% de cobertura), com Ruff, Pyright e pytest aprovados. Nenhuma dependência de framework, banco ou rede foi introduzida. A política de URL deste PR está registrada na [ADR 0010](../decisions/0010-politica-url-ssrf.md). O ADR 0009 (prefixo/versionamento) será aberto no PR 4, quando as rotas existirem.

### PR 2 — Casos de uso e portas ✅ CONCLUÍDO (2026-11-26)

**Arquivos novos**

- `apps/api/src/a11ypulse/application/projects/__init__.py`
- `apps/api/src/a11ypulse/application/projects/ports.py`
- `apps/api/src/a11ypulse/application/projects/use_cases.py`
- `apps/api/tests/projects/test_use_cases.py`

**Conteúdo**

- Porta `ProjectRepository` com `create`, `get`, `list`, `update`, `deactivate`, `name_exists` e `url_exists`.
- Casos de uso `CreateProject`, `ListProjects`, `GetProject`, `UpdateProject`, `DeactivateProject`.
- Testes com repositório falso em memória, provando que a aplicação não conhece SQLAlchemy nem HTTP.

**Pronto quando:** casos de uso cobrem sucesso, não encontrado, nome duplicado e URL inválida.

**Resultado:** 12 testes em `tests/projects/test_use_cases.py` com repositório falso em memória; 57 testes no backend e 98,33% de cobertura. Ruff, Pyright e pytest aprovados.

### PR 3 — Persistência e primeira migração real ✅ CONCLUÍDO (2026-11-26)

**Arquivos novos/alterados**

- `apps/api/src/a11ypulse/infrastructure/projects/__init__.py`
- `apps/api/src/a11ypulse/infrastructure/projects/models.py`
- `apps/api/src/a11ypulse/infrastructure/projects/repository.py`
- `apps/api/src/a11ypulse/infrastructure/database.py` (session factory + `naming_convention`)
- `apps/api/alembic/env.py` (importar modelos para o metadata)
- `apps/api/alembic/versions/0002_projects.py`
- `apps/api/tests/projects/conftest.py`
- `apps/api/tests/projects/test_repository.py`

**Conteúdo**

- Modelos SQLAlchemy 2.x com `Mapped[...]`, `Uuid`, `String`, `Boolean`, `DateTime`, FKs, índices e constraints explícitas.
- `SqlAlchemyProjectRepository` implementando a porta e convertendo linhas ↔ entidades.
- `create_session_factory(engine)` ao lado de `create_db_engine`.
- Migração aditiva com `down_revision = "0001_baseline"` e `downgrade()` simétrico.
- Fixtures com SQLite em memória (`StaticPool`) para testes de repositório; Postgres real fica para validação manual/`docker compose`.

**Pronto quando:** `alembic upgrade head` cria as três tabelas e `downgrade -1` volta ao baseline sem resíduo.

**Resultado:** 11 testes em `tests/projects/test_repository.py` com SQLite em memória; constraints e nomes validados diretamente no metadata. 68 testes no backend e 98,64% de cobertura. Ciclo `upgrade head → downgrade base → upgrade head` executado com sucesso em SQLite e, depois, no Postgres do Compose.

### PR 4 — HTTP: schemas, dependências e router ✅ CONCLUÍDO (2026-11-26)

**Arquivos novos/alterados**

- `apps/api/src/a11ypulse/presentation/projects/__init__.py`
- `apps/api/src/a11ypulse/presentation/projects/schemas.py`
- `apps/api/src/a11ypulse/presentation/projects/dependencies.py`
- `apps/api/src/a11ypulse/presentation/projects/router.py`
- `apps/api/src/a11ypulse/presentation/app.py`
- `apps/api/tests/projects/test_api.py`
- `apps/api/README.md`
- `packages/contracts/README.md`

**Conteúdo**

- Schemas Pydantic de entrada/saída; regras de negócio continuam no domínio.
- `get_session` lido de `app.state.session_factory`; composição explícita repositório → casos de uso.
- `app.include_router(projects_router)` com prefixo `/api/v1/projects`.
- CORS ampliado para `GET`, `POST`, `PATCH`, `DELETE`.
- Mapeamento de erros de domínio para `400`, `404` e `409`, sem vazar detalhes internos.
- `app.dependency_overrides[get_session]` usado nos testes de API.

**Contrato mínimo**

| Método | Rota | Sucesso |
| --- | --- | --- |
| `POST` | `/api/v1/projects` | `201` com projeto criado |
| `GET` | `/api/v1/projects` | `200` com lista |
| `GET` | `/api/v1/projects/{id}` | `200` / `404` |
| `PATCH` | `/api/v1/projects/{id}` | `200` / `404` / `409` |
| `POST` | `/api/v1/projects/{id}/deactivate` | `204` / `404` |

Aplicações e URLs monitoradas podem começar como parte do payload de criação do projeto para manter a primeira fatia pequena; rotas próprias para elas ficam para o refine da Etapa 1.

**Pronto quando:** o OpenAPI gerado mostra as rotas, os testes de API passam e `/health` continua intacto.

**Resultado:** 12 testes em `tests/projects/test_api.py`, incluindo OpenAPI, CORS, 400/404/409 e inativação sem exclusão física. 80 testes no backend e 97,44% de cobertura. ADR `0009` registrado; `/health` inalterado.

### PR 5 — Frontend mínimo e acessível ✅ CONCLUÍDO (2026-11-26)

**Arquivos novos**

- `apps/web/src/app/projects/page.tsx` e `page.test.tsx`
- `apps/web/src/app/projects/new/page.tsx` e `page.test.tsx`
- `apps/web/src/features/projects/project-list.tsx` e `.test.tsx`
- `apps/web/src/features/projects/project-form.tsx` e `.test.tsx`
- `apps/web/src/lib/projects.ts` (cliente HTTP e tipos)
- `apps/web/e2e/projects.spec.ts`

**Conteúdo**

- `/projects`: lista semântica com `<table>`, `<caption>` e `<th scope="col">`, estado vazio claro e link “Novo projeto”.
- `/projects/new`: formulário nativo com `<label>` por campo, `<fieldset>/<legend>` para `UrlEnvironment`, botão de envio e resumo de erro com `role="alert"`.
- Cliente HTTP fino usando `NEXT_PUBLIC_API_BASE_URL` e o prefixo `/api/v1`.
- Cada página com `<main id="conteudo">` para manter o link de salto funcional.
- Server Action com validação no servidor; não confiar apenas no navegador.
- Com `cacheComponents: true`, envolver a busca assíncrona da lista em `<Suspense>`.
- Manter `/` como landing técnica, no máximo acrescentando link para `/projects`; não transformar em dashboard.

**Pronto quando:** navegação por teclado, listagem, criação e mensagens de erro têm testes unitários e E2E.

**Resultado:** 23 testes Vitest (`project-list`, `project-form`, validação do formulário e testes antigos) e 5 testes E2E em Chromium com a API real do Compose. Páginas assíncronas são cobertas por E2E porque o Vitest não suporta Server Components assíncronos; os componentes de apresentação e a validação pura têm testes unitários. `/projects` usa `<Suspense>` para `fetch` e `searchParams`, conforme `cacheComponents: true`. A home recebeu apenas um link para `/projects`.

### PR 6 — Documentação, ADRs e validação final ✅ CONCLUÍDO (2026-11-26)

- Abrir ADR `0009` (prefixo/versionamento) e ADR `0010` (política de URL/SSRF).
- Atualizar `docs/roadmap/evolution.md` quando a implementação iniciar (`IN_PROGRESS`) e terminar (`DONE`).
- Atualizar README raiz, README da API, README web, `docs/architecture/overview.md`, `docs/development/README.md` e `packages/contracts/README.md`.
- Registrar em `docs/roadmap/evolution.md` o resultado da pesquisa sobre SSRF e versionamento de URLs.
- Rodar a matriz de validação da seção 8.

**Resultado:** READMEs e documentação de arquitetura/desenvolvimento atualizados, ADRs `0009` e `0010` aceitos, `scripts/check.ps1` ajustado para invocar Pyright via `uv run python -m pyright` (o executável direto é bloqueado por política de Controle de Aplicativo no Windows). Dockerfile da API passou a copiar `alembic.ini`/`alembic` e executar `alembic upgrade head` antes do `uvicorn`; o Compose passa `http://api:8000` como base da API para o frontend em container. Matriz completa executada com sucesso: 80 testes backend, 23 Vitest, 5 E2E, `next build`, Bandit, pip-audit e `docker compose up -d --build --wait` com todos os healthchecks aprovados.

## 6. Estratégia de testes

| Camada | Tipo de teste | Ferramenta | O que protege |
| --- | --- | --- | --- |
| Domínio | Unitário puro | pytest | Nomes, duplicidade, URL, enum; sem I/O |
| Aplicação | Unitário com fake repository | pytest | Orquestração e erros de caso de uso |
| Infraestrutura | Repositório com SQLite em memória | pytest + SQLAlchemy | Mapeamento, constraints, inativação |
| API | TestClient com `dependency_overrides` | pytest + FastAPI | Status codes, schemas, erros sem detalhes internos |
| Frontend | Componente/página | Vitest + Testing Library | Semântica, labels, estados vazio/erro |
| Frontend | Navegação e teclado | Playwright Chromium | Fluxo listar → criar e foco |

O gate global de cobertura do backend é 80% com branch coverage. Como os novos módulos são vários, implementar domínio e aplicação com testes antes da infraestrutura evita queda temporária do gate.

## 7. Riscos e mitigação

| Risco | Mitigação |
| --- | --- |
| Ausência de sessão/DI hoje | Introduzir `get_session` e `app.state.session_factory` no PR 4; usar overrides nos testes |
| CORS bloqueia escrita do browser | Ampliar `allow_methods` no mesmo PR do router |
| Autogenerate vazio | Importar modelos em `alembic/env.py` antes de gerar `0002` |
| Diferença SQLite × Postgres | Usar tipos genéricos do SQLAlchemy, varchar + CHECK para enum; validar a migração no Compose |
| SSRF/dns rebinding | Validação no domínio agora e revalidação imediatamente antes de qualquer fetch nas etapas seguintes; ADR `0010` |
| Sem autenticação até a Etapa 9 | Manter dados globais e declarar isso; não simular RBAC na UI |
| Next 16 `cacheComponents` | `<Suspense>` na listagem e seguir os guards locais em `node_modules/next/dist/docs` |
| Quebra de testes do placeholder | Ajustar `src/app/page.test.tsx` e `e2e/home.spec.ts` somente se a home mudar |
| CI não valida migração | Adicionar job com service Postgres para `alembic upgrade head && alembic downgrade -1`, ou registrar validação manual obrigatória no PR 6 |

## 8. Definição de pronto

Comandos que devem passar antes de marcar a Etapa 1 como `DONE`:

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
uv run alembic downgrade -1
uv run alembic upgrade head

# Frontend (na raiz)
pnpm lint
pnpm format:check
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e

# Ambiente completo
docker compose up -d --build --wait
```

Critérios de aceite do roadmap devem estar todos marcados, com atenção especial a:

- regras de domínio em `domain/projects`, não em schemas ou rotas;
- endpoints com validação e testes com banco isolado;
- interface de listagem/cadastro acessível, sem dashboard analítico;
- nenhuma funcionalidade das Etapas 2–9 antecipada.

## 9. Fora de escopo desta etapa

- crawler, descoberta de rotas e execução de Playwright/axe-core;
- normalização de achados, findings e fingerprints;
- relatórios, indicadores e comparações;
- agendamento, monitoramento, alertas e integrações;
- IA, autenticação, usuários, organizações e RBAC;
- deploy, cloud, Kubernetes e exportador real de telemetria.
