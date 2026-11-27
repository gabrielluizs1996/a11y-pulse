# Plano de implementação — Etapa 2: Scan Orchestrator

> Plano concluído. A Etapa 2 está **DONE** em [`evolution.md`](evolution.md).

## 1. Objetivo

Responder “como uma auditoria é solicitada, enfileirada e acompanhada?” sem bloquear requisições HTTP e sem implementar o motor de acessibilidade (Etapa 3).

A entrega deve ser a menor vertical slice que prove:

- transições de status explícitas e testadas no domínio;
- criação de `Scan` e publicação de job com identificador de correlação;
- worker fino, delegando a um caso de uso;
- idempotência por `job_id` (reenvio não duplica Scan);
- logs estruturados com duração e falha;
- nenhum crawler, Playwright, axe-core, findings, relatório, agendamento ou UI de auditoria.

## 2. Premissas vindas das Etapas 0 e 1

- `Projects`, `Application` e `MonitoredUrl` já existem com URL canonizada no domínio.
- `/api/v1` é o prefixo de produto (ADR 0009); `/health` fica fora dele.
- `ProjectRepository` é uma `Protocol` em `application/projects/ports.py`; SQLAlchemy implementa a porta sem `commit()`.
- `create_session_factory`, `create_db_engine` e `Base` já existem; `env.py` importa os modelos para `--autogenerate`.
- Celery já tem broker/backend no Redis, serialização JSON, fila `a11ypulse` e tarefa técnica `a11ypulse.ping` (ADR 0005).
- Correlação HTTP já usa `X-Request-ID` com `structlog.contextvars` (Etapa 0).
- A URL monitorada deve ser revalidada antes de qualquer fetch (ADR 0010).

## 3. Decisões de desenho

1. **`ScanRequest`** é a intenção validada (ids, URL canonizada, ambiente, correlação e chave de idempotência). **`Scan`** é o agregado persistido com status e histórico. **`ScanJob`** é o payload mínimo trocado com o broker (`job_id`, `scan_id`, `correlation_id`).
2. **Idempotência:** `job_id` é `uuid4` ou `uuid5` determinístico quando o cliente informa `idempotency_key`. `Scan.id` também é derivado de `job_id`, e `scans.job_id` tem `UNIQUE`. `get_by_job_id` e estados terminais tornam o reenvioSafe.
3. **Transições:** `queued → running → completed | failed`; `queued → failed` é permitido para falhas antes da execução. Estados terminais não transicionam. Toda transição passa por `ensure_valid_transition` no domínio.
4. **Retry:** falhas transitórias do executor viram `ScanExecutionError`; o worker usa `self.retry` com `max_retries`, backoff exponencial e limite superior vindos de `Settings`. Esgotadas as tentativas, `FailScan` registra `failed`. Erros de domínio não são retentados.
5. **Executor:** `ScanExecutor` é uma porta. A implementação da Etapa 2 é `NoOpScanExecutor`, que registra `checks_executed=0` e uma nota explícita de que a análise automatizada chega na Etapa 3. Nenhuma auditoria é fingida.
6. **Revalidação da URL:** `RunScan` chama `validate_monitored_url` imediatamente antes de delegar ao executor. A checão do endereço já resolvido (DNS rebinding/redirects) fica para o fetch real na Etapa 3.
7. **Correlação:** o middleware passa a expor o `request_id` em `request.state`; a API envia `correlation_id` no payload e o worker faz `bind_contextvars`/`clear_contextvars`. Logs de duração e falha usam `structlog.get_logger()`.
8. **Sem frontend nesta etapa:** não há critério de interface no roadmap; a acompanhamento via UI surge com relatórios/monitoramento.

## 4. Fatias previstas

### PR 1 — Domínio puro

- `domain/scans/value_objects.py`: `ScanStatus`, `ScanTarget`, `ScanExecutionResult`.
- `domain/scans/rules.py`: `ScanTransitionError`, `ensure_valid_transition`, normalização de correlação/chave/falha, geração de `job_id`/`scan_id`.
- `domain/scans/entities.py`: `ScanRequest`, `Scan`, `ScanJob` com `_to_dict`/`from_dict` versionado.
- Testes puros de regras, transições e payload.

### PR 2 — Aplicação

- `application/scans/ports.py`: `ScanRepository`, `ScanJobDispatcher`, `ScanExecutor`.
- `application/scans/use_cases.py`: `RequestScan`, `GetScan`, `ListScans`, `RunScan`, `FailScan` e DTOs/erros.
- Repositório falso, dispatcher falso e executor falso nos testes.

### PR 3 — Persistência e migração

- `infrastructure/scans/models.py`: tabela `scans` com `UNIQUE(job_id)`, `CHECK(status)` e FKs para `projects`/`monitored_urls`.
- `infrastructure/scans/repository.py`: conversão entidade ↔ linha; `flush()` sem `commit()`.
- `alembic/versions/0003_scans.py` com `downgrade()` simétrico; `env.py` importa os modelos.

### PR 4 — Celery, worker e configuração

- Novos campos em `Settings` (timeouts, retries, backoff, expiração) com validação.
- `infrastructure/scans/dispatcher.py`: `CeleryScanJobDispatcher`.
- `infrastructure/scans/executor.py`: `NoOpScanExecutor`.
- `workers/scans.py`: tarefa fina + helper testável com logs, retry e correlação.
- Registro da tarefa em `workers/celery_app.py`; `create_celery_app` com `acks_late`, `prefetch=1`, timeouts e `max_retries`.

### PR 5 — HTTP

- `presentation/scans/schemas.py`, `dependencies.py`, `router.py`.
- `POST /api/v1/scans` (201 na criação, 200 no replay), `GET /api/v1/scans`, `GET /api/v1/scans/{id}`.
- Override de `get_session` e `get_dispatcher` nos testes; CORS/OpenAPI inalterados.

### PR 6 — Documentação e validação final

- ADRs de idempotência/payload e de retry/observabilidade do worker.
- READMEs e roadmap atualizados; Etapa 2 marcada `DONE` após a matriz completa.

## 5. Estratégia de testes

| Camada | Abordagem |
| --- | --- |
| Domínio | Funções puras, sem banco,Redis ou Celery |
| Aplicação | Fakes em memória; cobre sucesso, replay, ausência e erro transitório |
| Repositório | SQLite em memória (`StaticPool`), constraints e conversão |
| Worker | Helper `process_scan_job` com fakes, sem Redis/broker reais |
| API | `TestClient` com `dependency_overrides`; dispatcher falso |
| Integração | `docker compose up -d --build --wait` + POST/GET de Scan real |

## 6. Fora de escopo

- Playwright, axe-core, navegação, extração de evidências e findings.
- Relatórios, dashboards, agendamento, alertas e integrações.
- Autenticação, autorização e multi-tenancy.
- Interface web para auditorias.
