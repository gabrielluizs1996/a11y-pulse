from __future__ import annotations

from typing import Protocol
from uuid import UUID

from a11ypulse.domain.scans.entities import Scan, ScanJob
from a11ypulse.domain.scans.value_objects import ScanExecutionResult, ScanStatus


class ScanRepository(Protocol):
    """Persistência do módulo `scans`, sem detalhes de banco de dados."""

    def create(self, scan: Scan) -> Scan: ...

    def get(self, scan_id: UUID) -> Scan | None: ...

    def get_by_job_id(self, job_id: UUID) -> Scan | None: ...

    def list(
        self,
        *,
        project_id: UUID | None = None,
        status: ScanStatus | None = None,
    ) -> list[Scan]: ...

    def update(self, scan: Scan) -> Scan: ...


class ScanJobDispatcher(Protocol):
    """Publicação do job no broker, sem depender de Celery."""

    def dispatch(self, job: ScanJob) -> None: ...


class ScanExecutor(Protocol):
    """Execução da auditoria. Substituída pelo motor da Etapa 3."""

    def execute(self, scan: Scan) -> ScanExecutionResult: ...
