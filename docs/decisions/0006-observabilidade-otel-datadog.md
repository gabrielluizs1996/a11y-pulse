# ADR 0006 — OpenTelemetry e Datadog como estratégia de observabilidade

- **Status:** Aceita
- **Data:** 2026-11-26

## Contexto

Observabilidade é um pilar do produto. A APIs e os workers precisarão de logs correlacionados, traces de requisições/tarefas e métricas. O ambiente local não pode depender de conta externa.

## Decisão

Adotar `structlog` para logs estruturados em JSON e OpenTelemetry como padrão de instrumentação. Variáveis `DD_SERVICE`, `DD_ENV` e `DD_VERSION` mapeiam atributos de recurso OTel, preparando o envio de spans/ logs para Datadog no futuro. A instrumentação começa desligada (`OTEL_ENABLED=false`) e sem exportador obrigatório.

## Alternativas consideradas

- **Logging de texto simples:** insuficiente para busca e correlação.
- **SDK proprietário Datadog direto no código:** acoplaria a aplicação a um fornecedor e dificultaria testes locais.
- **Somente métricas Prometheus:** não cobre logs e traces desde a fundação.

## Consequências

- Logs locais já possuem timestamp, nível, serviço e `request_id`.
- A aplicação não exige conta Datadog nem collector para rodar.
- Será necessário adicionar `trace_id`/`span_id` ao contexto de logging quando a instrumentação for ativada de fato.
- Dashboards, alertas e retenção são decisões futuras; este ADR define apenas o caminho de evolução.
