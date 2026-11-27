from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from a11ypulse.application.scans.ports import ScanJobDispatcher
from a11ypulse.config.settings import Settings
from a11ypulse.domain.scans.entities import ScanJob
from a11ypulse.presentation.app import create_app
from a11ypulse.presentation.projects.dependencies import get_session
from a11ypulse.presentation.scans.dependencies import get_dispatcher


def _settings() -> Settings:
    return Settings(
        database_url="sqlite://",
        redis_url="redis://localhost:6379/0",
        service_name="a11ypulse-api",
        web_origin="http://localhost:3000",
    )


class FakeDispatcher:
    def __init__(self) -> None:
        self.jobs: list[ScanJob] = []

    def dispatch(self, job: ScanJob) -> None:
        self.jobs.append(job)


@pytest.fixture
def client(
    session_factory: sessionmaker[Session],
) -> Iterator[tuple[TestClient, FakeDispatcher]]:
    application = create_app(_settings())
    dispatcher = FakeDispatcher()

    def override_get_session() -> Iterator[Session]:
        with session_factory() as session:
            try:
                yield session
            except Exception:
                session.rollback()
                raise
            else:
                session.commit()

    def override_get_dispatcher() -> ScanJobDispatcher:
        return dispatcher

    application.dependency_overrides[get_session] = override_get_session
    application.dependency_overrides[get_dispatcher] = override_get_dispatcher
    with TestClient(application) as test_client:
        yield test_client, dispatcher


def _target(client: TestClient) -> tuple[str, str]:
    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Site",
            "applications": [
                {
                    "name": "Público",
                    "monitored_urls": [{"url": "HTTP://Example.com", "environment": "production"}],
                }
            ],
        },
    )
    assert response.status_code == 201
    body = response.json()
    return body["id"], body["applications"][0]["monitored_urls"][0]["id"]


def _post_scan(
    client: TestClient,
    project_id: str,
    monitored_url_id: str,
    *,
    key: str | None = None,
    request_id: str = "req-api-1",
) -> Any:
    payload: dict[str, object] = {
        "project_id": project_id,
        "monitored_url_id": monitored_url_id,
    }
    if key is not None:
        payload["idempotency_key"] = key
    return client.post(
        "/api/v1/scans",
        json=payload,
        headers={"X-Request-ID": request_id},
    )


def test_request_scan_returns_201_and_queued_status(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, dispatcher = client
    project_id, url_id = _target(test_client)

    response = _post_scan(test_client, project_id, url_id)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"
    assert body["url"] == "http://example.com/"
    assert body["environment"] == "production"
    assert body["correlation_id"] == "req-api-1"
    assert body["attempts"] == 0
    assert body["checks_executed"] == 0
    assert response.headers["X-Request-ID"] == "req-api-1"
    assert len(dispatcher.jobs) == 1
    assert str(dispatcher.jobs[0].scan_id) == body["id"]
    assert dispatcher.jobs[0].correlation_id == "req-api-1"


def test_request_scan_replays_with_200_and_does_not_redispatch(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, dispatcher = client
    project_id, url_id = _target(test_client)

    first = _post_scan(test_client, project_id, url_id, key="exec:1")
    replay = _post_scan(test_client, project_id, url_id, key="exec:1", request_id="req-api-2")

    assert first.status_code == 201
    assert replay.status_code == 200
    assert replay.json()["id"] == first.json()["id"]
    assert replay.json()["correlation_id"] == "req-api-1"
    assert len(dispatcher.jobs) == 1


def test_request_scan_without_key_creates_a_new_scan_each_time(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, dispatcher = client
    project_id, url_id = _target(test_client)

    first = _post_scan(test_client, project_id, url_id)
    second = _post_scan(test_client, project_id, url_id)

    assert first.json()["id"] != second.json()["id"]
    assert len(dispatcher.jobs) == 2


def test_request_scan_missing_project_or_url_returns_404(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, _dispatcher = client
    project_id, url_id = _target(test_client)

    assert _post_scan(test_client, str(uuid4()), url_id).status_code == 404
    assert _post_scan(test_client, project_id, str(uuid4())).status_code == 404


def test_request_scan_with_invalid_idempotency_key_returns_422(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, _dispatcher = client
    project_id, url_id = _target(test_client)

    response = _post_scan(test_client, project_id, url_id, key="chave com espaço")

    assert response.status_code == 422


def test_list_and_get_scans_with_filters(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, _dispatcher = client
    project_id, url_id = _target(test_client)
    created = _post_scan(test_client, project_id, url_id, key="a").json()

    listed = test_client.get("/api/v1/scans")
    assert [item["id"] for item in listed.json()] == [created["id"]]

    by_project = test_client.get("/api/v1/scans", params={"project_id": project_id})
    assert [item["id"] for item in by_project.json()] == [created["id"]]

    by_status = test_client.get("/api/v1/scans", params={"status": "queued"})
    assert [item["id"] for item in by_status.json()] == [created["id"]]

    wrong_status = test_client.get("/api/v1/scans", params={"status": "completed"})
    assert wrong_status.json() == []

    found = test_client.get(f"/api/v1/scans/{created['id']}")
    assert found.status_code == 200
    assert found.json()["job_id"] == created["job_id"]


def test_get_missing_scan_returns_404(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, _dispatcher = client

    response = test_client.get(f"/api/v1/scans/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Scan não encontrado"


def test_openapi_exposes_scan_routes(
    client: tuple[TestClient, FakeDispatcher],
) -> None:
    test_client, _dispatcher = client

    paths = test_client.get("/openapi.json").json()["paths"]

    assert "/api/v1/scans" in paths
    assert "get" in paths["/api/v1/scans"]
    assert "post" in paths["/api/v1/scans"]
    assert "/api/v1/scans/{scan_id}" in paths
    assert "/health" in paths
