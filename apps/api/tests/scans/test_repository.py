from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan, ScanRequest
from a11ypulse.domain.scans.value_objects import (
    ScanExecutionResult,
    ScanStatus,
)
from a11ypulse.infrastructure.database import Base
from a11ypulse.infrastructure.projects.repository import SqlAlchemyProjectRepository
from a11ypulse.infrastructure.scans.models import ScanModel
from a11ypulse.infrastructure.scans.repository import SqlAlchemyScanRepository


@dataclass
class ProjectContext:
    factory: sessionmaker[Session]
    project_id: UUID
    application_id: UUID
    monitored_url_id: UUID


def _scan(context: ProjectContext, *, key: str = "a") -> Scan:
    request = ScanRequest.create(
        project_id=context.project_id,
        application_id=context.application_id,
        monitored_url_id=context.monitored_url_id,
        url="HTTP://Example.com",
        environment=UrlEnvironment.PRODUCTION,
        correlation_id="req-1",
        idempotency_key=key,
    )
    return Scan.from_request(request)


@pytest.fixture
def context(session_factory: sessionmaker[Session]) -> Iterator[ProjectContext]:
    project = Project(name="Site")
    application = Application(name="Público", project_id=project.id)
    url = MonitoredUrl.from_url("https://example.com/", UrlEnvironment.PRODUCTION, application.id)
    application.add_monitored_url(url)
    project.add_application(application)
    with session_factory() as session:
        SqlAlchemyProjectRepository(session).create(project)
        session.commit()
    yield ProjectContext(
        factory=session_factory,
        project_id=project.id,
        application_id=application.id,
        monitored_url_id=url.id,
    )


def test_create_and_get_preserves_value_objects(context: ProjectContext) -> None:
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        scan = _scan(context)
        repository.create(scan)
        session.commit()

    with context.factory() as session:
        found = SqlAlchemyScanRepository(session).get(scan.id)

    assert found is not None
    assert found.job_id == scan.job_id
    assert found.environment is UrlEnvironment.PRODUCTION
    assert found.status is ScanStatus.QUEUED
    assert found.url == "http://example.com/"


def test_get_by_job_id_and_missing_scan(context: ProjectContext) -> None:
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        scan = _scan(context)
        repository.create(scan)
        session.commit()
        found = repository.get_by_job_id(scan.job_id)

    assert found is not None
    assert found.id == scan.id
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        assert repository.get_by_job_id(uuid4()) is None
        assert repository.get(uuid4()) is None


def test_list_filters_and_orders_by_creation(context: ProjectContext) -> None:
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        first = _scan(context, key="a")
        second = _scan(context, key="b")
        first.created_at = datetime(2026, 1, 1, tzinfo=UTC)
        second.created_at = datetime(2026, 2, 1, tzinfo=UTC)
        repository.create(first)
        repository.create(second)
        second.start()
        repository.update(second)
        session.commit()

    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        assert [item.id for item in repository.list()] == [second.id, first.id]
        assert [item.id for item in repository.list(project_id=context.project_id)] == [
            second.id,
            first.id,
        ]
        assert [item.id for item in repository.list(status=ScanStatus.RUNNING)] == [second.id]
        assert repository.list(project_id=uuid4()) == []
        assert repository.list(status=ScanStatus.FAILED) == []


def test_update_persists_lifecycle_fields(context: ProjectContext) -> None:
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        scan = _scan(context)
        repository.create(scan)
        scan.start()
        scan.complete(ScanExecutionResult(checks_executed=4, note="ok"))
        repository.update(scan)
        session.commit()

    with context.factory() as session:
        found = SqlAlchemyScanRepository(session).get(scan.id)

    assert found is not None
    assert found.status is ScanStatus.COMPLETED
    assert found.attempts == 1
    assert found.checks_executed == 4
    assert found.execution_note == "ok"
    assert found.started_at is not None
    assert found.finished_at is not None


def test_update_missing_scan_raises(session_factory: sessionmaker[Session]) -> None:
    missing = ProjectContext(session_factory, uuid4(), uuid4(), uuid4())
    with session_factory() as session, pytest.raises(ValueError, match="não encontrado"):
        SqlAlchemyScanRepository(session).update(_scan(missing))


def test_job_id_is_unique(context: ProjectContext) -> None:
    with context.factory() as session:
        repository = SqlAlchemyScanRepository(session)
        repository.create(_scan(context))
        with pytest.raises(IntegrityError):
            repository.create(_scan(context))
        session.rollback()


def test_status_check_constraint(context: ProjectContext) -> None:
    with context.factory() as session:
        scan = _scan(context)
        session.add(
            ScanModel(
                id=uuid4(),
                job_id=uuid4(),
                project_id=scan.project_id,
                application_id=scan.application_id,
                monitored_url_id=scan.monitored_url_id,
                url=scan.url,
                environment=scan.environment.value,
                status="desconhecido",
                correlation_id=scan.correlation_id,
                attempts=0,
                checks_executed=0,
                created_at=scan.created_at,
                updated_at=scan.updated_at,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_metadata_uses_deterministic_constraint_names() -> None:
    table = Base.metadata.tables["scans"]
    names = {constraint.name for constraint in table.constraints}

    assert {"pk_scans", "uq_scans_job_id", "ck_scans_status_values"} <= names
    assert {
        "fk_scans_project_id_projects",
        "fk_scans_application_id_applications",
        "fk_scans_monitored_url_id_monitored_urls",
    } <= names
    assert {index.name for index in table.indexes} == {"ix_scans_status", "ix_scans_project_id"}
