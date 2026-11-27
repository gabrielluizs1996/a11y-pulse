# ADR 0011 — Idempotência e payload do job de Scan

- **Status:** Aceita
- **Data:** 2026-11-27

## Contexto

A Etapa 2 precisa criar uma auditoria sem bloquear a requisição HTTP. A API publica uma mensagem no Celery e o worker a consome em outro processo. Nesse modelo, o reenvio pode acontecer por retry do broker, `acks_late`, perda de conexão com o resultado ou repetição involuntária do cliente. Sem uma chave estável, o mesmo pedido geraria vários `scans` e auditorias duplicadas.

Também é necessário um contrato mínimo entre API e worker: o payload precisa carregar contexto suficiente para correlacionar logs e localizar o agregado, sem transportar o objeto de domínio inteiro nem depender de serialização de classes.

## Decisão

Distinguir três conceitos:

- **`ScanRequest`** é a intenção validada (ids do projeto/aplicação/URL, URL canonizada, ambiente, correlação e chave de idempotência).
- **`Scan`** é o agregado persistido, com status e histórico de execução.
- **`ScanJob`** é o payload mínimo e versionado enviado ao broker: `version`, `job_id`, `scan_id` e `correlation_id`.

Regras de idempotência:

- `job_id` é `uuid4()` quando o cliente não informa chave; com `idempotency_key`, é `uuid5` determinístico derivado da chave.
- `Scan.id` também é `uuid5` derivado de `job_id`, e `scans.job_id` tem `UNIQUE` no banco.
- `RequestScan` consulta `get_by_job_id` antes de criar: reenvio com a mesma chave retorna o Scan existente com `created=false` (HTTP 200) e **não** publica outro job.
- `RunScan` e `FailScan` são idempotentes: estados terminais não transicionam nem reexecutam.

Contrato do payload:

- `version=1`; versão desconhecida é rejeitada com `ScanPayloadError` e não vira uma execução.
- O job é enviado como `kwargs={"payload": job.to_dict()}` para `a11ypulse.scans.run`, com serialização JSON.
- A URL **não** viaja no payload: o worker busca o `Scan` persistido pelo `job_id` e revalida a URL antes da execução (ADR 0010).

A chave de idempotência aceita apenas `[A-Za-z0-9._:-]` (até 128 caracteres), com `strip()`; valores inválidos são rejeitados na borda HTTP e novamente no domínio.

## Alternativas consideradas

- **Usar `scan_id` como única chave:** o cliente não conhece o id antes da criação e não haveria forma de repetir um pedido com segurança.
- **Idempotência apenas no broker:** Celery deduplica por task id, mas não impede a criação de dois Scans antes do envio.
- **Enviar a URL no job:** evitaria uma consulta, mas duplicaria estado e permitiria que um job antigo executasse uma URL diferente da persistida.
- **Payload sem versão:** quebraria workers em deploy gradual quando o contrato evoluir.

## Consequências

- Reenvios são seguros mesmo com `task_acks_late=True` e retry do worker.
- A API expõe `idempotency_key` em `/api/v1/scans`; sem chave, cada POST cria um Scan novo (comportamento explícito).
- O domínio `scans` não depende de Celery, Redis ou Pydantic; o payload é um `Mapping` simples.
- Uma mudança incompatível no payload exige nova versão e aceitação temporária da versão anterior no worker.
- Esta decisão não cobre agendamento recorrente (Etapa 6); lá será necessária uma chave derivada de `schedule_id` + data.
