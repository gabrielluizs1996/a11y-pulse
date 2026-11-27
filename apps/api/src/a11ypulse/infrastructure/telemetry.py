import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from a11ypulse.config.settings import Settings

logger = structlog.get_logger()


def setup_telemetry(app: FastAPI, settings: Settings) -> None:
    """Inicializa traces só quando `OTEL_ENABLED` é verdadeiro.

    Sem endpoint OTLP, o provider existe e não exporta spans. O ambiente local
    não precisa de collector nem de conta Datadog.
    """

    if not settings.otel_enabled:
        logger.info("telemetry_disabled")
        return

    resource = Resource.create(
        {
            "service.name": settings.dd_service or settings.service_name,
            "deployment.environment": settings.dd_env or settings.environment,
            "service.version": settings.dd_version or "0.1.0",
        },
    )
    provider = TracerProvider(resource=resource)
    if settings.otel_exporter_otlp_endpoint:
        provider.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint),
            ),
        )
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)
    logger.info("telemetry_enabled", exporter=bool(settings.otel_exporter_otlp_endpoint))
