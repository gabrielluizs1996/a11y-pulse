from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.application.scans.ports import ScanExecutor, ScanJobDispatcher, ScanRepository
from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.rules import DomainValidationError, validate_monitored_url
from a11ypulse.domain.scans.entities import Scan, ScanJob, ScanRequest
from a11ypulse.domain.scans.rules import is_terminal
from a11ypulse.domain.scans.value_objects import ScanExecutionResult, ScanStatus


class ScanApplicationError(Exception):
    """Erro de orquestração, independente de framework ou persistência."""


class ProjectNotFoundError(ScanApplicationError):
    pass


class MonitoredUrlNotFoundError(ScanApplicationError):
    pass


class ScanNotFoundError(ScanApplicationError):
    pass


class ScanValidationError(ScanApplicationError):
    pass


class ScanExecutionError(ScanApplicationError):
    """Falha transitória do executor; o worker pode reenviar o job."""


@dataclass(frozen=True, slots=True)
class RequestScanInput:
    project_id: UUID
    monitored_url_id: UUID
    correlation_id: str | None = None
    idempotency_key: str | None = None


@dataclass(frozen=True, slots=True)
class ScanRequestResult:
    scan: Scan
    created: bool


@dataclass(frozen=True, slots=True)
class RunScanInput:
    job_id: UUID
    scan_id: UUID
    correlation_id: str


def _find_target(
    project: Project,
    monitored_url_id: UUID,
) -> tuple[Application, MonitoredUrl] | None:
    for application in project.applications:
        for monitored_url in application.monitored_urls:
            if monitored_url.id == monitored_url_id:
                return application, monitored_url
    return None


def _previous_result(scan: Scan) -> ScanExecutionResult:
    note = scan.execution_note or scan.failure_reason or "Execução anterior sem detalhes"
    return ScanExecutionResult(checks_executed=scan.checks_executed, note=note)


class RequestScan:
    """Cria o Scan em `queued` e publica o job no broker."""

    def __init__(
        self,
        projects: ProjectRepository,
        scans: ScanRepository,
        dispatcher: ScanJobDispatcher,
    ) -> None:
        self._projects = projects
        self._scans = scans
        self._dispatcher = dispatcher

    def execute(self, data: RequestScanInput) -> ScanRequestResult:
        project = self._projects.get(data.project_id)
        if project is None:
            raise ProjectNotFoundError("Projeto não encontrado")

        target = _find_target(project, data.monitored_url_id)
        if target is None:
            raise MonitoredUrlNotFoundError("URL monitorada não encontrada no projeto")
        application, monitored_url = target

        request = ScanRequest.create(
            project_id=project.id,
            application_id=application.id,
            monitored_url_id=monitored_url.id,
            url=str(monitored_url.url),
            environment=monitored_url.environment,
            correlation_id=data.correlation_id,
            idempotency_key=data.idempotency_key,
        )

        existing = self._scans.get_by_job_id(request.job_id)
        if existing is not None:
            return ScanRequestResult(scan=existing, created=False)

        scan = self._scans.create(Scan.from_request(request))
        self._dispatcher.dispatch(ScanJob.from_scan(scan))
        return ScanRequestResult(scan=scan, created=True)


class GetScan:
    def __init__(self, repository: ScanRepository) -> None:
        self._repository = repository

    def execute(self, scan_id: UUID) -> Scan:
        scan = self._repository.get(scan_id)
        if scan is None:
            raise ScanNotFoundError("Scan não encontrado")
        return scan


class ListScans:
    def __init__(self, repository: ScanRepository) -> None:
        self._repository = repository

    def execute(
        self,
        *,
        project_id: UUID | None = None,
        status: ScanStatus | None = None,
    ) -> list[Scan]:
        return self._repository.list(project_id=project_id, status=status)


class RunScan:
    """Executa um job de forma idempotente, sem conter regras na tarefa."""

    def __init__(self, repository: ScanRepository, executor: ScanExecutor) -> None:
        self._repository = repository
        self._executor = executor

    def execute(self, data: RunScanInput) -> ScanExecutionResult:
        scan = self._repository.get_by_job_id(data.job_id)
        if scan is None or scan.id != data.scan_id:
            raise ScanNotFoundError("Scan não encontrado para este job")

        if scan.status is ScanStatus.RUNNING or is_terminal(scan.status):
            return _previous_result(scan)

        try:
            # ADR 0010: revalidar a URL imediatamente antes da execução.
            validate_monitored_url(scan.url)
        except DomainValidationError as exc:
            scan.fail(str(exc))
            self._repository.update(scan)
            raise ScanValidationError(str(exc)) from exc

        scan.start()
        self._repository.update(scan)

        try:
            result = self._executor.execute(scan)
        except Exception as exc:
            message = str(exc).strip() or "Falha transitória na execução"
            raise ScanExecutionError(message) from exc

        scan.complete(result)
        self._repository.update(scan)
        return result


class FailScan:
    """Registra falha terminal ou de validação, também de forma idempotente."""

    def __init__(self, repository: ScanRepository) -> None:
        self._repository = repository

    def execute(self, scan_id: UUID, *, reason: str) -> Scan:
        scan = self._repository.get(scan_id)
        if scan is None:
            raise ScanNotFoundError("Scan não encontrado")
        if is_terminal(scan.status):
            return scan
        if scan.status is ScanStatus.QUEUED:
            scan.start()
        scan.fail(reason)
        return self._repository.update(scan)
