# Visão arquitetural

Este documento descreve a arquitetura adotada na fundação e o desenho esperado para os próximos módulos. Estão implementados o health check, a configuração básica, o módulo completo de `projects` (domínio, casos de uso, persistência, API versionada e interface web) e o módulo `scans` (orquestração assíncrona com Celery, persistência e API versionada). Motor de auditoria, achados e relatórios seguem planejados.

## Visão geral

O A11yPulse adota um **Modular Monolith** no backend. API e worker são processos separados que compartilham o mesmo código de domínio e aplicação. Não há microservices, service mesh, Kubernetes ou infraestrutura cloud nesta etapa.

O frontend é uma aplicação Next.js independente, responsável pela interface e por um cliente HTTP fino. A comunicação com a API já acontece via HTTP, com contratos versionados sob `/api/v1`; o cliente é executado no servidor do Next (Server Components e Server Actions).

```mermaid
flowchart LR
  U[Usuário] --> W[web - Next.js]
  W --> A[api - FastAPI]
  A --> P[(PostgreSQL)]
  A --> R[(Redis)]
  R --> K[worker - Celery]
  K --> P
  K --> R
```

## Responsabilidade de cada aplicação e pacote

| Parte | Responsabilidade | Fora de escopo agora |
| --- | --- | --- |
| `apps/web` | Rotas, componentes acessíveis, Server Actions e cliente HTTP de `projects` | Dashboard, formulários de auditoria e geração de clientes OpenAPI |
| `apps/api/src/a11ypulse/domain` | Entidades, value objects, enums e contratos centrais de `projects` e `scans` | Dependência de FastAPI, SQLAlchemy, Celery ou Pydantic de configuração |
| `apps/api/src/a11ypulse/application` | Casos de uso, DTOs e portas (`ProjectRepository`, `ScanRepository`, `ScanJobDispatcher`, `ScanExecutor`) | Regras de persistência ou transporte HTTP |
| `apps/api/src/a11ypulse/infrastructure` | SQLAlchemy, Alembic, Redis, Celery, HTTPX, logging e OpenTelemetry | Regras de negócio |
| `apps/api/src/a11ypulse/presentation` | Rotas HTTP, schemas de entrada/saída, middlewares e injeção de dependências | Persistência e regras de domínio |
| `apps/api/src/a11ypulse/workers` | Ponto de entrada do Celery, tarefa `a11ypulse.scans.run`, retry e contexto de correlação | Regras de negócio e execução de Playwright/axe-core |
| `apps/api/alembic` | Baseline vazio e migrações `0002_projects` e `0003_scans`; aplicadas no startup da API | Dados de negócio prévios |
| `packages/contracts` | Documentação da estratégia de contratos compartilhados | Geração de código e publicação de pacote |
| `compose.yaml` | Ambiente local com Postgres, Redis, API, worker e web | Deploy em produção |

## Fluxo esperado entre as partes

Três fluxos estão completos:

1. **Health check:** o cliente chama `GET /health`; o middleware de correlação aceita `X-Request-ID` ou gera um UUID e o registra no contexto de logging; a apresentação consulta as portas técnicas de Postgres e Redis; o resultado volta em JSON com `200` ou `503`.
2. **Cadastro de projeto:** o formulário em `/projects/new` submete uma Server Action no servidor do Next; a validação imediata roda no frontend e a validação autoritativa roda no domínio da API; a aplicação usa `ProjectRepository`, a infraestrutura persiste via SQLAlchemy e a apresentação devolve `201` ou um erro previsível; a action invalida `/projects` e redireciona com `?created=1`.
3. **Solicitação de Scan:** `POST /api/v1/scans` valida ids e chave de idempotência, cria `Scan` em `queued`, publica um `ScanJob` versionado via `ScanJobDispatcher` e responde `201` (ou `200` no replay); o worker consome `a11ypulse.scans.run`, revalida a URL, chama `RunScan` e registra duração/falha com o `correlation_id` recebido. `GET /api/v1/scans` e `GET /api/v1/scans/{id}` expõem o estado sem bloquear a requisição.

```mermaid
sequenceDiagram
  participant UI as web (Next)
  participant API as api (FastAPI)
  participant UC as casos de uso
  participant DB as PostgreSQL

  UI->>API: POST /api/v1/projects (Server Action)
  API->>UC: CreateProject(ProjectInput)
  UC->>UC: valida nome/URL no domínio
  UC->>DB: name_exists / url_exists / create
  DB-->>UC: projeto persistido
  UC-->>API: Project
  API-->>UI: 201 + JSON
  UI->>UI: revalidatePath + redirect(/projects?created=1)
```

O trecho de orquestração abaixo está implementado; `Accessibility Engine` e `Findings` ainda não existem (o executor atual é `NoOpScanExecutor`, com `checks_executed=0`):

```mermaid
sequenceDiagram
  participant UI as web
  participant API as api
  participant SO as Scan Orchestrator
  participant BR as Redis/Celery
  participant AE as Accessibility Engine
  participant FI as Findings
  participant DB as PostgreSQL
  participant RE as Reports

  UI->>API: solicita auditoria
  API->>SO: cria Scan
  SO->>BR: enfileira execução
  BR->>AE: executa Playwright + axe-core
  AE->>FI: envia resultados brutos
  FI->>DB: persiste achados normalizados
  RE->>DB: consulta histórico e compara execuções
```

A execução automatizada cobre apenas verificações automatizáveis. Testes manuais, tecnologias assistivas e avaliação com pessoas com deficiência permanecem parte do processo de qualidade de acessibilidade.

## Princípios de dependência do backend

- O domínio não conhece frameworks; ele define o que o produto precisa fazer, não como faz.
- A aplicação orquestra casos de uso e depende de portas, nunca de implementações concretas.
- A infraestrutura implementa portas e detalhes técnicos: SQLAlchemy, Redis, Celery, HTTPX e telemetria.
- A apresentação depende da aplicação para executar casos de uso e define schemas de transporte.
- Configuração é responsabilidade da borda (`config/` e composição de dependências), não das regras de negócio.
- Não há repositórios genéricos nem camadas que apenas repassam chamadas.

## Estratégia de modularização

A separação por módulo foi introduzida com `projects` na Etapa 1 e repetida com `scans` na Etapa 2, evitando diretórios vazios especulativos. Os demais módulos serão criados quando houver código real. A forma adotada é:

```text
domain/<modulo>/          entidades, value objects, enums e regras
application/<modulo>/     casos de uso e portas
infrastructure/<modulo>/  adaptadores de persistência e integrações
presentation/<modulo>/    rotas e schemas
```

Módulos implementados: `projects` e `scans`. Módulos futuros: `accessibility`, `findings`, `reports`, `monitoring` e `integrations`. Cada módulo poderá crescer sem acoplar os demais, mantendo um único deploy de API e um único código compartilhado pelo worker.

## Estratégia de contratos entre frontend e backend

- A API é a fonte única de verdade dos contratos, expondo OpenAPI a partir dos schemas Pydantic em `/docs` e `/openapi.json`.
- O frontend usa um cliente HTTP fino com tipos alinhados ao contrato de `projects`; a geração automática de clientes fica para quando houver mais módulos estáveis.
- Rotas de produto usam `/api/v1` ([ADR 0009](../decisions/0009-versionamento-e-prefixo-api.md)); `/health` permanece sem versão por ser sonda operacional.
- `packages/contracts` registra a direção e as regras de versionamento, sem gerar código nesta etapa.
- Enums de domínio, como `UrlEnvironment` e `ScanStatus`, têm valores estáveis em `str`/varchar + CHECK.
- O contrato API ↔ worker é um payload versionado com `job_id`, `scan_id` e `correlation_id`, definido na [ADR 0011](../decisions/0011-idempotencia-e-payload-do-job.md); a política de retry e correlação está na [ADR 0012](../decisions/0012-retry-e-observabilidade-do-worker.md).

## Decisões intencionalmente adiadas

- Autenticação, autorização, RBAC e multi-tenancy.
- Crawler, execução de Playwright/axe-core e motor de análise.
- Persistência de findings, relatórios e dashboards.
- Agendamento de auditorias, regressões e alertas.
- Integrações GitHub e pipelines de CI/CD.
- Geração automática de clientes a partir do OpenAPI.
- Biblioteca visual pesada ou design system completo.
- OpenTelemetry com exportador real, Datadog Agent e dashboards.
- Kubernetes, microservices, service mesh e deploy cloud.
