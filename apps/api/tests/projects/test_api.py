from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from a11ypulse.config.settings import Settings
from a11ypulse.presentation.app import create_app
from a11ypulse.presentation.projects.dependencies import get_session


def _settings() -> Settings:
    return Settings(
        database_url="sqlite://",
        redis_url="redis://localhost:6379/0",
        service_name="a11ypulse-api",
        web_origin="http://localhost:3000",
    )


@pytest.fixture
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    application = create_app(_settings())

    def override_get_session() -> Iterator[Session]:
        with session_factory() as session:
            try:
                yield session
            except Exception:
                session.rollback()
                raise
            else:
                session.commit()

    application.dependency_overrides[get_session] = override_get_session
    with TestClient(application) as test_client:
        yield test_client


def _create(client: TestClient, name: str = "Site") -> dict[str, Any]:
    response = client.post(
        "/api/v1/projects",
        json={
            "name": name,
            "description": "Monitoramento",
            "applications": [
                {
                    "name": "Público",
                    "monitored_urls": [{"url": "HTTP://Example.com", "environment": "production"}],
                }
            ],
        },
    )
    assert response.status_code == 201
    return response.json()


def test_create_project_returns_201_with_canonical_url(client: TestClient) -> None:
    body = _create(client)

    assert body["name"] == "Site"
    assert body["description"] == "Monitoramento"
    assert body["applications"][0]["monitored_urls"][0]["url"] == "http://example.com/"


def test_list_and_get_project(client: TestClient) -> None:
    created = _create(client)

    listed = client.get("/api/v1/projects")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [created["id"]]

    found = client.get(f"/api/v1/projects/{created['id']}")
    assert found.status_code == 200
    assert found.json()["name"] == "Site"


def test_get_missing_project_returns_404(client: TestClient) -> None:
    response = client.get(f"/api/v1/projects/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Projeto não encontrado"


def test_patch_project_returns_200(client: TestClient) -> None:
    created = _create(client)

    response = client.patch(
        f"/api/v1/projects/{created['id']}",
        json={"name": " Novo nome ", "description": "Nova descrição"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Novo nome"
    assert response.json()["description"] == "Nova descrição"


def test_patch_project_with_duplicate_name_returns_409(client: TestClient) -> None:
    _create(client, "Primeiro")
    second = _create(client, "Segundo")

    response = client.patch(f"/api/v1/projects/{second['id']}", json={"name": "primeiro"})

    assert response.status_code == 409


def test_create_project_with_unsafe_url_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Site",
            "applications": [
                {
                    "name": "Público",
                    "monitored_urls": [
                        {"url": "http://localhost/admin", "environment": "production"}
                    ],
                }
            ],
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Host da URL monitorada não é permitido"


def test_create_project_with_unknown_environment_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Site",
            "applications": [
                {
                    "name": "Público",
                    "monitored_urls": [{"url": "https://example.com", "environment": "producao"}],
                }
            ],
        },
    )

    assert response.status_code == 422


def test_deactivate_project_returns_204_and_keeps_record(client: TestClient) -> None:
    created = _create(client)

    response = client.post(f"/api/v1/projects/{created['id']}/deactivate")

    assert response.status_code == 204
    assert response.content == b""
    found = client.get(f"/api/v1/projects/{created['id']}")
    assert found.json()["active"] is False


def test_deactivate_missing_project_returns_404(client: TestClient) -> None:
    response = client.post(f"/api/v1/projects/{uuid4()}/deactivate")

    assert response.status_code == 404


def test_openapi_exposes_versioned_routes(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert "/api/v1/projects" in paths
    assert "/api/v1/projects/{project_id}" in paths
    assert "/api/v1/projects/{project_id}/deactivate" in paths
    assert "/health" in paths


def test_cors_allows_writing_from_web_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/projects",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert "POST" in response.headers["access-control-allow-methods"]


def test_health_keeps_working_with_projects_router(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("a11ypulse.presentation.health.check_postgres", lambda _engine: None)
    monkeypatch.setattr("a11ypulse.presentation.health.check_redis", lambda _url: None)

    response = client.get("/health")

    assert response.status_code == 200
