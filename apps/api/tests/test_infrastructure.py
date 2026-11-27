import json
from unittest.mock import MagicMock

import pytest

from a11ypulse.config.settings import Settings
from a11ypulse.infrastructure.celery_app import create_celery_app
from a11ypulse.infrastructure.database import create_db_engine
from a11ypulse.infrastructure.http import create_http_client
from a11ypulse.infrastructure.logging import configure_logging
from a11ypulse.infrastructure.redis import check_redis
from a11ypulse.infrastructure.telemetry import setup_telemetry
from a11ypulse.workers.celery_app import ping, ping_task


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+psycopg://a11ypulse:a11ypulse@localhost:5432/a11ypulse",
        "redis_url": "redis://localhost:6379/0",
        "service_name": "a11ypulse-api",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_json_log_includes_service_level_and_timestamp(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(_settings(log_format="json"))
    import structlog

    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id="req-123")
    structlog.get_logger().info("health_checked")
    structlog.contextvars.clear_contextvars()

    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["event"] == "health_checked"
    assert payload["service"] == "a11ypulse-api"
    assert payload["level"] == "info"
    assert payload["request_id"] == "req-123"
    assert "timestamp" in payload


def test_console_logging_configures() -> None:
    configure_logging(_settings(log_format="console"))


def test_check_redis_pings_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    client = MagicMock()
    client.ping.return_value = True

    def from_url(*_args: object, **_kwargs: object) -> MagicMock:
        return client

    monkeypatch.setattr("a11ypulse.infrastructure.redis.Redis.from_url", from_url)

    check_redis("redis://localhost:6379/0")

    client.ping.assert_called_once()
    client.close.assert_called_once()


def test_check_redis_rejects_negative_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    client = MagicMock()
    client.ping.return_value = False

    def from_url(*_args: object, **_kwargs: object) -> MagicMock:
        return client

    monkeypatch.setattr("a11ypulse.infrastructure.redis.Redis.from_url", from_url)

    with pytest.raises(RuntimeError):
        check_redis("redis://localhost:6379/0")

    client.close.assert_called_once()


def test_create_db_engine_accepts_postgres_and_other_dialects() -> None:
    postgres_engine = create_db_engine(
        "postgresql+psycopg://a11ypulse:a11ypulse@localhost:5432/a11ypulse",
    )
    sqlite_engine = create_db_engine("sqlite://")

    assert postgres_engine.dialect.name == "postgresql"
    assert sqlite_engine.dialect.name == "sqlite"
    postgres_engine.dispose()
    sqlite_engine.dispose()


def test_http_client_uses_timeout() -> None:
    client = create_http_client(timeout_seconds=3)
    try:
        assert client.timeout.read == 3
    finally:
        client.close()


def test_celery_app_uses_json_and_ping_returns_pong() -> None:
    app = create_celery_app(_settings())

    assert app.conf.task_serializer == "json"
    assert ping() == "pong"
    assert ping_task.name == "a11ypulse.ping"


def test_telemetry_stays_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    instrument = MagicMock()
    monkeypatch.setattr(
        "a11ypulse.infrastructure.telemetry.FastAPIInstrumentor.instrument_app",
        instrument,
    )
    from fastapi import FastAPI

    setup_telemetry(FastAPI(), _settings(otel_enabled=False))

    instrument.assert_not_called()


def test_telemetry_enables_exporter_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    instrument = MagicMock()
    exporter = MagicMock()
    processor = MagicMock()
    monkeypatch.setattr(
        "a11ypulse.infrastructure.telemetry.FastAPIInstrumentor.instrument_app",
        instrument,
    )
    monkeypatch.setattr(
        "a11ypulse.infrastructure.telemetry.OTLPSpanExporter",
        exporter,
    )
    monkeypatch.setattr(
        "a11ypulse.infrastructure.telemetry.BatchSpanProcessor",
        processor,
    )
    from fastapi import FastAPI

    setup_telemetry(
        FastAPI(),
        _settings(
            otel_enabled=True,
            otel_exporter_otlp_endpoint="http://localhost:4318/v1/traces",
            dd_service="a11ypulse-api",
            dd_env="test",
            dd_version="0.1.0",
        ),
    )

    exporter.assert_called_once()
    processor.assert_called_once()
    instrument.assert_called_once()


def test_worker_entry_delegates_to_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, list[str]] = {}

    def worker_main(argv: list[str]) -> None:
        captured["argv"] = argv

    monkeypatch.setattr("a11ypulse.workers.celery_app.celery_app.worker_main", worker_main)
    from a11ypulse.workers.__main__ import main

    main()

    assert captured["argv"] == ["worker", "--loglevel=info"]
