from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
import structlog
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from a11ypulse.application.scans.use_cases import (
    FailScan,
    RunScan,
    RunScanInput,
    ScanExecutionError,
    ScanNotFoundError,
)
from a11ypulse.config.settings import Settings
from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan, ScanJob, ScanRequest
from a11ypulse.domain.scans.rules import ScanPayloadError
from a11ypulse.domain.scans.value_objects import ScanStatus
from a11ypulse.infrastructure.celery_app import create_celery_app
from a11ypulse.infrastructure.database import Base, create_session_factory
from a11ypulse.infrastructure.projects.repository import SqlAlchemyProjectRepository
from a11ypulse.infrastructure.scans.dispatcher import (
    SCAN_TASK_NAME,
    CeleryScanJobDispatcher,
)
from a11ypulse.infrastructure.scans.executor import NoOpScanExecutor
from a11ypulse.infrastructure.scans.repository import SqlAlchemyScanRepository
from a11ypulse.workers.scans import process_scan_job, run_scan_task, scan_use_cases


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "sqlite://",
        "redis_url": "redis://localhost:6379/0",
        "service_name": "a11ypulse-worker",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _payload() -> dict[str, object]:
    request = ScanRequest.create(
        project_id=uuid4(),
        application_id=uuid4(),
        monitored_url_id=uuid4(),
        url="https://example.com/",
        environment=UrlEnvironment.PRODUCTION,
        correlation_id="corr-1",
    )
    return ScanJob.from_scan(Scan.from_request(request)).to_dict()


class RetrySignal(Exception):
    pass


class FakeTask:
    def __init__(self, retries: int = 0) -> None:
        self.request = SimpleNamespace(retries=retries)
        self.countdowns: list[int] = []

    def retry(self, *, exc: BaseException, countdown: int) -> Any:
        self.countdowns.append(countdown)
        raise RetrySignal from exc


def test_noop_executor_does_not_claim_verifications() -> None:
    result = NoOpScanExecutor().execute(cast(Scan, MagicMock()))

    assert result.checks_executed == 0
    assert "Etapa 3" in result.note
    assert "nenhuma verificação foi executada" in result.note


def test_dispatcher_sends_versioned_payload_to_scan_queue() -> None:
    celery = MagicMock()
    job = ScanJob.from_dict(_payload())

    CeleryScanJobDispatcher(celery).dispatch(job)

    celery.send_task.assert_called_once_with(
        SCAN_TASK_NAME,
        kwargs={"payload": job.to_dict()},
    )


def test_create_celery_app_applies_scan_policy() -> None:
    app = create_celery_app(
        _settings(
            scan_max_retries=7,
            scan_retry_backoff_seconds=2,
            scan_job_time_limit_seconds=90,
            scan_job_soft_time_limit_seconds=60,
            scan_result_expires_seconds=120,
        )
    )

    assert app.conf.task_acks_late is True
    assert app.conf.task_reject_on_worker_lost is True
    assert app.conf.worker_prefetch_multiplier == 1
    assert app.conf.task_max_retries == 7
    assert app.conf.task_time_limit == 90
    assert app.conf.task_soft_time_limit == 60
    assert app.conf.result_expires == 120


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"scan_max_retries": -1}, "scan_max_retries"),
        ({"scan_retry_backoff_seconds": -1}, "scan_retry_backoff_seconds"),
        ({"scan_job_soft_time_limit_seconds": 300}, "soft"),
        ({"scan_job_soft_time_limit_seconds": 0}, "soft"),
        ({"scan_retry_backoff_seconds": 61}, "backoff"),
    ],
)
def test_settings_reject_invalid_scan_policy(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        _settings(**overrides)


def test_scan_task_is_registered() -> None:
    from a11ypulse.workers.celery_app import scan_task

    assert scan_task.name == SCAN_TASK_NAME


def test_process_scan_job_completes_with_checks_count() -> None:
    payload = _payload()
    run = MagicMock()
    run.execute.return_value = MagicMock(checks_executed=0)
    fail = MagicMock()

    result = process_scan_job(
        payload,
        run_scan=cast(RunScan, run),
        fail_scan=cast(FailScan, fail),
        retry=MagicMock(),
        attempt=0,
        max_retries=3,
        service_name="a11ypulse-worker",
    )

    assert result["status"] == "completed"
    assert result["checks_executed"] == 0
    assert result["correlation_id"] == "corr-1"
    fail.execute.assert_not_called()
    assert structlog.contextvars.get_contextvars() == {}


def test_process_scan_job_retries_transient_error_before_limit() -> None:
    payload = _payload()
    error = ScanExecutionError("timeout")
    run = MagicMock()
    run.execute.side_effect = error
    fail = MagicMock()
    retry = MagicMock(side_effect=RetrySignal)

    with pytest.raises(RetrySignal):
        process_scan_job(
            payload,
            run_scan=cast(RunScan, run),
            fail_scan=cast(FailScan, fail),
            retry=retry,
            attempt=1,
            max_retries=3,
            service_name="a11ypulse-worker",
        )

    retry.assert_called_once_with(error, 1)
    fail.execute.assert_not_called()


def test_process_scan_job_fails_terminally_after_retries() -> None:
    payload = _payload()
    run = MagicMock()
    run.execute.side_effect = ScanExecutionError("timeout")
    fail = MagicMock()
    retry = MagicMock()

    result = process_scan_job(
        payload,
        run_scan=cast(RunScan, run),
        fail_scan=cast(FailScan, fail),
        retry=retry,
        attempt=3,
        max_retries=3,
        service_name="a11ypulse-worker",
    )

    assert result["status"] == "failed"
    assert result["failure_reason"] == "timeout"
    fail.execute.assert_called_once_with(UUID(cast(str, result["scan_id"])), reason="timeout")
    retry.assert_not_called()


def test_process_scan_job_fails_without_retry_on_domain_error() -> None:
    payload = _payload()
    run = MagicMock()
    run.execute.side_effect = ScanNotFoundError("Scan não encontrado")
    fail = MagicMock()
    retry = MagicMock()

    result = process_scan_job(
        payload,
        run_scan=cast(RunScan, run),
        fail_scan=cast(FailScan, fail),
        retry=retry,
        attempt=0,
        max_retries=3,
        service_name="a11ypulse-worker",
    )

    assert result["status"] == "failed"
    fail.execute.assert_called_once()
    retry.assert_not_called()


def test_process_scan_job_rejects_invalid_payload() -> None:
    with pytest.raises(ScanPayloadError):
        process_scan_job(
            {"version": 99},
            run_scan=cast(RunScan, MagicMock()),
            fail_scan=cast(FailScan, MagicMock()),
            retry=MagicMock(),
            attempt=0,
            max_retries=3,
            service_name="a11ypulse-worker",
        )


def test_scan_task_uses_exponential_backoff_capped_by_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = _payload()
    task = FakeTask(retries=2)
    run = MagicMock()
    run.execute.side_effect = ScanExecutionError("timeout")
    fail = MagicMock()

    @contextmanager
    def fake_use_cases() -> Iterator[tuple[RunScan, FailScan]]:
        yield cast(RunScan, run), cast(FailScan, fail)

    monkeypatch.setattr("a11ypulse.workers.scans.scan_use_cases", fake_use_cases)
    monkeypatch.setattr(
        "a11ypulse.workers.scans.get_settings",
        lambda: _settings(
            scan_max_retries=5,
            scan_retry_backoff_seconds=7,
            scan_retry_backoff_max_seconds=10,
        ),
    )

    with pytest.raises(RetrySignal):
        run_scan_task(cast(Any, task), payload)

    assert task.countdowns == [10]


def test_scan_task_commits_success(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _payload()
    task = FakeTask()
    run = MagicMock()
    run.execute.return_value = MagicMock(checks_executed=0)
    fail = MagicMock()

    @contextmanager
    def fake_use_cases() -> Iterator[tuple[RunScan, FailScan]]:
        yield cast(RunScan, run), cast(FailScan, fail)

    monkeypatch.setattr("a11ypulse.workers.scans.scan_use_cases", fake_use_cases)
    monkeypatch.setattr("a11ypulse.workers.scans.get_settings", lambda: _settings())

    result = run_scan_task(cast(Any, task), payload)

    assert result["status"] == "completed"
    assert task.countdowns == []
    assert ScanStatus(cast(str, result["status"])) is ScanStatus.COMPLETED


def _worker_engine() -> Any:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


def _persist_scan(engine: Any) -> Scan:
    factory = create_session_factory(engine)
    with factory() as session:
        project = Project(name="Site")
        application = Application(name="Público", project_id=project.id)
        url = MonitoredUrl.from_url(
            "https://example.com/", UrlEnvironment.PRODUCTION, application.id
        )
        application.add_monitored_url(url)
        project.add_application(application)
        SqlAlchemyProjectRepository(session).create(project)
        scan = Scan.from_request(
            ScanRequest.create(
                project_id=project.id,
                application_id=application.id,
                monitored_url_id=url.id,
                url=str(url.url),
                environment=url.environment,
                correlation_id="corr-worker",
            )
        )
        SqlAlchemyScanRepository(session).create(scan)
        session.commit()
    return scan


def test_scan_use_cases_commits_completed_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = _worker_engine()
    monkeypatch.setattr("a11ypulse.workers.scans._engine", lambda: engine)
    scan = _persist_scan(engine)

    with scan_use_cases() as (run_scan, _fail_scan):
        run_scan.execute(
            RunScanInput(
                job_id=scan.job_id,
                scan_id=scan.id,
                correlation_id=scan.correlation_id,
            )
        )

    with create_session_factory(engine)() as session:
        found = SqlAlchemyScanRepository(session).get(scan.id)

    assert found is not None
    assert found.status is ScanStatus.COMPLETED
    assert found.checks_executed == 0
    assert "Etapa 3" in (found.execution_note or "")
    engine.dispose()


def test_scan_use_cases_rolls_back_on_unexpected_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = _worker_engine()
    monkeypatch.setattr("a11ypulse.workers.scans._engine", lambda: engine)
    scan = _persist_scan(engine)

    with pytest.raises(RuntimeError, match="boom"), scan_use_cases() as (_run_scan, fail_scan):
        fail_scan.execute(scan.id, reason="não persistir")
        raise RuntimeError("boom")

    with create_session_factory(engine)() as session:
        found = SqlAlchemyScanRepository(session).get(scan.id)

    assert found is not None
    assert found.status is ScanStatus.QUEUED
    assert found.failure_reason is None
    engine.dispose()


def test_registered_celery_task_binds_self_and_persists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from a11ypulse.workers.celery_app import celery_app

    engine = _worker_engine()
    monkeypatch.setattr("a11ypulse.workers.scans._engine", lambda: engine)
    monkeypatch.setattr("a11ypulse.workers.scans.get_settings", lambda: _settings())
    scan = _persist_scan(engine)
    job = ScanJob(
        job_id=scan.job_id,
        scan_id=scan.id,
        correlation_id=scan.correlation_id,
    )

    task = celery_app.tasks[SCAN_TASK_NAME]
    result = task.apply(kwargs={"payload": job.to_dict()}, throw=True)

    assert result.successful()
    assert result.result["status"] == "completed"
    with create_session_factory(engine)() as session:
        found = SqlAlchemyScanRepository(session).get(scan.id)
    assert found is not None
    assert found.status is ScanStatus.COMPLETED
    engine.dispose()
