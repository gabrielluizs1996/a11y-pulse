# Observabilidade

A observabilidade é um pilar do A11yPulse. Esta entrega prepara a fundação: logs estruturados, correlação de requisições e pontos de extensão para traces e métricas. Não há dashboards, alertas ou envio de dados para serviços externos.

## Logs estruturados no backend

O logging usa `structlog` e é configurado em `apps/api/src/a11ypulse/infrastructure/logging.py`.

- `LOG_FORMAT=json` produz logs em JSON; `LOG_FORMAT=console` produz saída legível para desenvolvimento humano.
- Todo evento inclui `timestamp` ISO-8601 em UTC, `level`, `event`, `service` e contexto adicional.
- Correlação: o middleware HTTP aceita `X-Request-ID` (validado, no máximo 128 caracteres seguros) ou gera um UUID. O valor fica em `structlog.contextvars`, é devolvido no header `X-Request-ID` e aparece em todos os logs daquela requisição.
- A configuração é idempotente o bastante para a aplicação e os workers, que a chamam na inicialização.

Exemplo de evento JSON:

```json
{
  "request_id": "req-123",
  "service": "a11ypulse-api",
  "level": "info",
  "event": "health_checked",
  "timestamp": "2026-11-26T12:00:00.000000Z"
}
```

Os testes em `apps/api/tests/test_infrastructure.py` validam os campos obrigatórios e a propagação do `request_id`.

## OpenTelemetry como padrão de instrumentação

`setup_telemetry()` em `infrastructure/telemetry.py` é o ponto de extensão:

- `OTEL_ENABLED=false` (padrão): a instrumentação não é ativada e nenhum collector é necessário.
- `OTEL_ENABLED=true`: um `TracerProvider` é configurado com atributos de recurso padronizados e o FastAPI é instrumentado.
- `OTEL_EXPORTER_OTLP_ENDPOINT` define para onde os spans serão exportados. Sem endpoint, o provider existe mas não exporta nada.

Atributos de recurso usados hoje:

| Atributo OTel | Origem |
| --- | --- |
| `service.name` | `DD_SERVICE` ou `SERVICE_NAME` |
| `deployment.environment` | `DD_ENV` ou `ENVIRONMENT` |
| `service.version` | `DD_VERSION` ou versão da aplicação |

Isso permite que a mesma configuração sirva para um Agent Datadog, um collector OTLP local ou outro backend compatível, sem acoplar o código a um fornecedor.

## Datadog como destino futuro

Nenhuma conta Datadog é necessária para executar o ambiente local. Quando a instrumentação evoluir, o caminho previsto é:

1. **Logs:** o Datadog Agent coleta os logs JSON e usa `service`, `level` e `request_id` como atributos de consulta.
2. **Traces:** spans OTLP enviados ao Agent/OTLP ingest são correlacionados aos logs por `trace_id` e `span_id`, que passarão a ser injetados no contexto de logging.
3. **Métricas:** instrumentação de FastAPI, Celery e banco exportará métricas via OTel; indicadores de produto (taxa de regressões, achados por severidade) virão dos dados de domínio, não de logs.
4. **Dashboards e alertas:** serão criados quando houver métricas estáveis; não fazem parte desta entrega.

## Próximos passos de instrumentação

- Adicionar propagação de `traceparent` no middleware e nos clientes HTTP.
- Instrumentar tarefas Celery com o mesmo `TracerProvider`.
- Injetar `trace_id`/`span_id` automaticamente nos logs estruturados.
- Definir um conjunto pequeno de métricas de goldens sinais (latência, erros, tráfego e saturação) antes de pensar em alertas.
- Documentar configuração de ambiente local com um collector OTLP opcional, sem exigir credenciais externas.
