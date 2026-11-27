from collections.abc import Iterator
from dataclasses import dataclass
from typing import cast
from uuid import UUID, uuid4

import pytest

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.application.scans.use_cases import (
    FailScan,
    GetScan,
    ListScans,
    MonitoredUrlNotFoundError,
    ProjectNotFoundError,
    RequestScan,
    RequestScanInput,
    RunScan,
    RunScanInput,
    ScanExecutionError,
    ScanNotFoundError,
    ScanValidationError,
)
from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan, ScanJob
from a11ypulse.domain.scans.value_objects import (
    ScanExecutionResult,
    ScanStatus,
)


class FakeProjectRepository:
    def __init__(self, project: Project) -> None:
        self.project = project

    def get(self, project_id: UUID) -> Project | None:
        return self.project if project_id == self.project.id else None


class FakeScanRepository:
    def __init__(self) -> None:
        self._items: dict[UUID, Scan] = {}
        self.versions: dict[UUID, int] = {}

    def create(self, scan: Scan) -> Scan:
        self._items[scan.id] = scan
        self.versions[scan.id] = 0
        return scan

    def get(self, scan_id: UUID) -> Scan | None:
        return self._items.get(scan_id)

    def get_by_job_id(self, job_id: UUID) -> Scan | None:
        return next((scan for scan in self._items.values() if scan.job_id == job_id), None)

    def list(
        self,
        *,
        project_id: UUID | None = None,
        status: ScanStatus | None = None,
    ) -> list[Scan]:
        return [
            scan
            for scan in self._items.values()
            if project_id is None or scan.project_id == project_id
            if status is None or scan.status is status
        ]

    def update(self, scan: Scan) -> Scan:
        self._items[scan.id] = scan
        self.versions[scan.id] = self.versions.get(scan.id, 0) + 1
        return scan


class FakeDispatcher:
    def __init__(self) -> None:
        self.jobs: list[ScanJob] = []

    def dispatch(self, job: ScanJob) -> None:
        self.jobs.append(job)


class FakeExecutor:
    def __init__(
        self,
        result: ScanExecutionResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result or ScanExecutionResult(checks_executed=2, note="executado")
        self.error = error
        self.calls: list[UUID] = []

    def execute(self, scan: Scan) -> ScanExecutionResult:
        self.calls.append(scan.id)
        if self.error is not None:
            raise self.error
        return self.result


@dataclass
class Context:
    project: Project
    monitored_url: MonitoredUrl
    scans: FakeScanRepository
    dispatcher: FakeDispatcher
    use_case: RequestScan


@pytest.fixture
def context() -> Iterator[Context]:
    project = Project(name="Site")
    application = Application(name="Público", project_id=project.id)
    monitored_url = MonitoredUrl.from_url(
        "HTTP://Example.com", UrlEnvironment.PRODUCTION, application.id
    )
    application.add_monitored_url(monitored_url)
    project.add_application(application)
    scans = FakeScanRepository()
    dispatcher = FakeDispatcher()
    yield Context(
        project=project,
        monitored_url=monitored_url,
        scans=scans,
        dispatcher=dispatcher,
        use_case=RequestScan(
            cast(ProjectRepository, FakeProjectRepository(project)),
            scans,
            dispatcher,
        ),
    )


def _request(
    context: Context,
    *,
    correlation_id: str = "req-1",
    idempotency_key: str | None = None,
) -> UUID:
    result = context.use_case.execute(
        RequestScanInput(
            project_id=context.project.id,
            monitored_url_id=context.monitored_url.id,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
        )
    )
    return result.scan.id


def _run_input(context: Context, scan_id: UUID) -> RunScanInput:
    job = context.dispatcher.jobs[0]
    return RunScanInput(job_id=job.job_id, scan_id=scan_id, correlation_id="req-1")


def test_request_scan_creates_queued_scan_and_dispatches_job(context: Context) -> None:
    scan_id = _request(context)
    scan = context.scans.get(scan_id)

    assert scan is not None
    assert scan.status is ScanStatus.QUEUED
    assert scan.url == "http://example.com/"
    assert scan.correlation_id == "req-1"
    assert len(context.dispatcher.jobs) == 1
    assert context.dispatcher.jobs[0].scan_id == scan_id


def test_request_scan_with_key_is_idempotent(context: Context) -> None:
    first_id = _request(context, idempotency_key="exec:1")
    replay = context.use_case.execute(
        RequestScanInput(
            project_id=context.project.id,
            monitored_url_id=context.monitored_url.id,
            correlation_id="req-2",
            idempotency_key="exec:1",
        )
    )

    assert replay.created is False
    assert replay.scan.id == first_id
    assert len(context.scans.list()) == 1
    assert len(context.dispatcher.jobs) == 1


def test_request_scan_with_different_keys_creates_new_scans(context: Context) -> None:
    _request(context, idempotency_key="exec:1")
    _request(context, idempotency_key="exec:2")

    assert len(context.scans.list()) == 2


def test_request_scan_rejects_missing_project_and_url(context: Context) -> None:
    with pytest.raises(ProjectNotFoundError):
        context.use_case.execute(
            RequestScanInput(project_id=uuid4(), monitored_url_id=context.monitored_url.id)
        )
    with pytest.raises(MonitoredUrlNotFoundError):
        context.use_case.execute(
            RequestScanInput(project_id=context.project.id, monitored_url_id=uuid4())
        )


def test_request_scan_accepts_unsafe_correlation_id(context: Context) -> None:
    scan_id = _request(context, correlation_id="inválido\n")
    scan = context.scans.get(scan_id)

    assert scan is not None
    assert UUID(scan.correlation_id)


def test_get_and_list_scans(context: Context) -> None:
    first_id = _request(context, idempotency_key="a")
    _request(context, idempotency_key="b")

    assert GetScan(context.scans).execute(first_id).id == first_id
    assert len(ListScans(context.scans).execute(project_id=context.project.id)) == 2
    assert len(ListScans(context.scans).execute(project_id=uuid4())) == 0
    assert len(ListScans(context.scans).execute(status=ScanStatus.QUEUED)) == 2
    assert len(ListScans(context.scans).execute(status=ScanStatus.COMPLETED)) == 0
    with pytest.raises(ScanNotFoundError):
        GetScan(context.scans).execute(uuid4())


def test_run_scan_completes_and_persists_result(context: Context) -> None:
    scan_id = _request(context)
    executor = FakeExecutor()

    result = RunScan(context.scans, executor).execute(_run_input(context, scan_id))

    assert result.checks_executed == 2
    assert executor.calls == [scan_id]
    scan = context.scans.get(scan_id)
    assert scan is not None
    assert scan.status is ScanStatus.COMPLETED
    assert scan.checks_executed == 2
    assert scan.attempts == 1
    assert scan.finished_at is not None
    assert context.scans.versions[scan_id] == 2  # start + complete


def test_run_scan_is_idempotent_on_redelivery(context: Context) -> None:
    scan_id = _request(context)
    executor = FakeExecutor()
    run = RunScan(context.scans, executor)
    data = _run_input(context, scan_id)

    run.execute(data)
    replay = run.execute(data)

    assert replay.note == "executado"
    assert executor.calls == [scan_id]
    assert len(context.scans.list()) == 1


def test_run_scan_does_not_execute_a_running_scan_twice(context: Context) -> None:
    scan_id = _request(context)
    scan = context.scans.get(scan_id)
    assert scan is not None
    scan.start()
    context.scans.update(scan)
    executor = FakeExecutor()

    result = RunScan(context.scans, executor).execute(_run_input(context, scan_id))

    assert executor.calls == []
    assert result.note == "Execução anterior sem detalhes"


def test_run_scan_rejects_job_scan_id_mismatch(context: Context) -> None:
    scan_id = _request(context)
    job = context.dispatcher.jobs[0]
    run = RunScan(context.scans, FakeExecutor())

    with pytest.raises(ScanNotFoundError):
        run.execute(RunScanInput(job_id=job.job_id, scan_id=uuid4(), correlation_id="req-1"))
    with pytest.raises(ScanNotFoundError):
        run.execute(RunScanInput(job_id=uuid4(), scan_id=scan_id, correlation_id="req-1"))


def test_run_scan_fails_on_unsafe_url_before_executing(context: Context) -> None:
    scan_id = _request(context)
    scan = context.scans.get(scan_id)
    assert scan is not None
    scan.url = "http://localhost/admin"
    context.scans.update(scan)
    executor = FakeExecutor()

    with pytest.raises(ScanValidationError):
        RunScan(context.scans, executor).execute(_run_input(context, scan_id))

    assert executor.calls == []
    failed = context.scans.get(scan_id)
    assert failed is not None
    assert failed.status is ScanStatus.FAILED


def test_run_scan_wraps_transient_executor_error(context: Context) -> None:
    scan_id = _request(context)

    with pytest.raises(ScanExecutionError, match="timeout"):
        RunScan(context.scans, FakeExecutor(error=RuntimeError("timeout"))).execute(
            _run_input(context, scan_id)
        )

    scan = context.scans.get(scan_id)
    assert scan is not None
    assert scan.status is ScanStatus.RUNNING
    assert scan.started_at is not None


def test_fail_scan_transitions_and_is_idempotent(context: Context) -> None:
    scan_id = _request(context)
    fail = FailScan(context.scans)

    scan = fail.execute(scan_id, reason="  falha  ")
    assert scan.status is ScanStatus.FAILED
    assert scan.failure_reason == "falha"
    assert fail.execute(scan_id, reason="outra") is scan

    running_id = _request(context, idempotency_key="outro")
    running = context.scans.get(running_id)
    assert running is not None
    running.start()
    context.scans.update(running)
    assert FailScan(context.scans).execute(running_id, reason="erro").status is ScanStatus.FAILED

    with pytest.raises(ScanNotFoundError):
        FailScan(context.scans).execute(uuid4(), reason="erro")
