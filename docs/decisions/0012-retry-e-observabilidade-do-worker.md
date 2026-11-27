# ADR 0012 — Retry e observabilidade do worker de Scan

- **Status:** Aceita
- **Data:** 2026-11-27

## Contexto

A auditoria será executada em um processo separado e pode falhar por motivos transitórios (indisponibilidade temporária da página, timeout de rede, restart do navegador na Etapa 3) ou por motivos definitivos (URL inválida, job corrompido, Scan inexistente). A Etapa 2 precisa de uma política que não transforme erro definitivo em loop de retry, nem marque uma falha recuperável como terminal na primeira tentativa.

A tarefa também precisa ser fina: regras de status e persistência devem ficar nos casos de uso, não no corpo da task. Por fim, logs precisam ser correlacionáveis com a requisição HTTP que originou o job.

## Decisão

- A tarefa Celery `a11ypulse.scans.run` apenas compõe dependências e chama `process_scan_job`, que delega a `RunScan` e `FailScan`. Nenhuma regra de negócio vive na task.
- Erros transitórios do executor são convertidos em `ScanExecutionError`. A task usa `self.retry(exc=..., countdown=...)` com backoff exponencial: `scan_retry_backoff_seconds * 2**attempt`, limitado por `scan_retry_backoff_max_seconds`.
- O número de tentativas vem de `scan_max_retries` (padrão 3). Ao esgotar, `FailScan` registra `failed` com o motivo e a task retorna um resultado de falha, sem reenviar.
- Erros de domínio/validação (`ScanValidationError`, `ScanNotFoundError`, payload inválido) **não** são retentados: `FailScan` registra a falha e a task termina. Isso inclui a revalidação da URL exigida pela ADR 0010, feita em `RunScan` imediatamente antes do executor.
- `queued → failed` é permitido para falhas anteriores à execução; `running → failed` para falhas durante a execução. Estados terminais não transicionam.
- A sessão do worker faz `flush()` nos casos de uso e `commit()`/`rollback()` na composição da task: retry e erros inesperados desfazem a transação; sucesso e falha tratada são confirmados.
- Configuração do Celery: `task_acks_late=True`, `task_reject_on_worker_lost=True`, `worker_prefetch_multiplier=1`, `task_time_limit`/`task_soft_time_limit` e `result_expires` vindos de `Settings`. Todas as variáveis têm prefixo `SCAN_` e estão em `.env.example` e `compose.yaml`.
- Correlação: o middleware HTTP expõe `request.state.request_id`; a API envia esse valor como `correlation_id` no job; o worker faz `bind_contextvars`/`clear_contextvars` com `correlation_id`, `job_id`, `scan_id` e `service`.
- Logs estruturados: `scan_completed` com `duration_ms` e `checks_executed`; `scan_execution_failed` com `attempt`, `duration_ms` e `failure_reason`; `scan_failed` na falha final; `scan_payload_invalid` para payload rejeitado.
- A implementação provisória da porta `ScanExecutor` é `NoOpScanExecutor`, que retorna `checks_executed=0` e uma nota explícita de que nenhuma verificação foi executada. A Etapa 3 a substitui pelo motor real; a Etapa 2 não finge auditoria.

## Alternativas consideradas

- **Retry ilimitado com `autoretry_for`:** mascara falhas definitivas e pode manter jobs presos na fila por horas.
- **Marcar `failed` na primeira falha transitória:** perderia recuperação simples e geraria ruído desnecessário.
- **Lógica de retry dentro de `RunScan`:** misturaria política de infraestrutura com regra de negócio e tornaria os casos de uso dependentes do Celery.
- **Sem exponencial:** retries em rajada agravariam a carga sobre o alvo já instável.
- **Logs sem correlação:** impossibilitaria seguir um job desde o POST até o worker em ambiente com múltiplas requisições.

## Consequências

- Um job transitório pode ser reexecutado com segurança: `get_by_job_id` + estados terminais evitam duplicar o Scan.
- `attempts` no agregado registra o início de cada execução local; o contador definitivo de tentativas do broker é `self.request.retries`.
- Timeouts e limites são configuráveis sem mudança de código; valores inválidos (negativos, soft ≥ hard, backoff acima do teto) falham na inicialização de `Settings`.
- A observabilidade usa o mesmo `structlog` da Etapa 0; não há nova infraestrutura de métricas nesta etapa.
- A política não cobre agendamento nem alertas; regressões e notificações permanecem nas Etapas 6 e 7.
