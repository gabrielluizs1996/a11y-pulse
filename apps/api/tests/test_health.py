from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from a11ypulse.config.settings import Settings, get_settings
from a11ypulse.infrastructure.database import check_postgres
from a11ypulse.presentation.app import create_app


def _settings() -> Settings:
    return Settings(
        database_url="postgresql+psycopg://a11ypulse:a11ypulse@localhost:5432/a11ypulse",
        redis_url="redis://localhost:6379/0",
        service_name="a11ypulse-api",
    )


def _postgres_ok(_engine: object) -> None:
    return None


def _redis_ok(_url: str) -> None:
    return None


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("a11ypulse.presentation.health.check_postgres", _postgres_ok)
    monkeypatch.setattr("a11ypulse.presentation.health.check_redis", _redis_ok)
    application = create_app(_settings())
    with TestClient(application) as test_client:
        yield test_client


def test_health_returns_ok_when_dependencies_pass(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "a11ypulse-api"
    assert body["checks"] == {"postgres": "ok", "redis": "ok"}


def test_health_returns_503_when_redis_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("a11ypulse.presentation.health.check_postgres", _postgres_ok)

    def fail_redis(_url: str) -> None:
        raise ConnectionError("redis indisponível")

    monkeypatch.setattr("a11ypulse.presentation.health.check_redis", fail_redis)
    application = create_app(_settings())

    with TestClient(application) as test_client:
        response = test_client.get("/health")

    assert response.status_code == 503
    assert response.json()["checks"]["redis"] == "error"
    assert response.json()["checks"]["postgres"] == "ok"
    assert "redis indisponível" not in response.text


def test_request_id_is_propagated(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "req-123"})

    assert response.headers["X-Request-ID"] == "req-123"


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "not a safe id"})

    request_id = response.headers["X-Request-ID"]
    assert request_id != "not a safe id"
    assert " " not in request_id


def test_check_postgres_executes_select(monkeypatch: pytest.MonkeyPatch) -> None:
    executed: list[str] = []

    class FakeConnection:
        def execute(self, statement: object) -> None:
            executed.append(str(statement))

        def __enter__(self) -> FakeConnection:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

    class FakeEngine:
        def connect(self) -> FakeConnection:
            return FakeConnection()

    check_postgres(FakeEngine())  # type: ignore[arg-type]
    assert executed == ["SELECT 1"]


def test_settings_treat_empty_optional_values_as_none() -> None:
    settings = Settings(
        database_url="postgresql+psycopg://localhost/a11ypulse",
        redis_url="redis://localhost:6379/0",
        otel_exporter_otlp_endpoint="",
        dd_service="",
    )

    assert settings.otel_exporter_otlp_endpoint is None
    assert settings.dd_service is None


def test_get_settings_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/from-env")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.setenv("SERVICE_NAME", "from-env")

    settings = get_settings()

    assert settings.database_url == "postgresql+psycopg://localhost/from-env"
    assert settings.service_name == "from-env"
    get_settings.cache_clear()
