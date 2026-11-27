from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan
from a11ypulse.domain.scans.value_objects import ScanStatus
from a11ypulse.infrastructure.scans.models import ScanModel


def _to_model(scan: Scan) -> ScanModel:
    return ScanModel(
        id=scan.id,
        job_id=scan.job_id,
        project_id=scan.project_id,
        application_id=scan.application_id,
        monitored_url_id=scan.monitored_url_id,
        url=scan.url,
        environment=scan.environment.value,
        status=scan.status.value,
        correlation_id=scan.correlation_id,
        idempotency_key=scan.idempotency_key,
        attempts=scan.attempts,
        checks_executed=scan.checks_executed,
        execution_note=scan.execution_note,
        started_at=scan.started_at,
        finished_at=scan.finished_at,
        failure_reason=scan.failure_reason,
        created_at=scan.created_at,
        updated_at=scan.updated_at,
    )


def _to_entity(model: ScanModel) -> Scan:
    return Scan(
        id=model.id,
        job_id=model.job_id,
        project_id=model.project_id,
        application_id=model.application_id,
        monitored_url_id=model.monitored_url_id,
        url=model.url,
        environment=UrlEnvironment(model.environment),
        status=ScanStatus(model.status),
        correlation_id=model.correlation_id,
        idempotency_key=model.idempotency_key,
        attempts=model.attempts,
        checks_executed=model.checks_executed,
        execution_note=model.execution_note,
        started_at=model.started_at,
        finished_at=model.finished_at,
        failure_reason=model.failure_reason,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlAlchemyScanRepository:
    """Implementação da porta `ScanRepository` com SQLAlchemy 2.x."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, scan: Scan) -> Scan:
        self._session.add(_to_model(scan))
        self._session.flush()
        return scan

    def get(self, scan_id: UUID) -> Scan | None:
        model = self._session.get(ScanModel, scan_id)
        return _to_entity(model) if model is not None else None

    def get_by_job_id(self, job_id: UUID) -> Scan | None:
        model = self._session.scalar(select(ScanModel).where(ScanModel.job_id == job_id))
        return _to_entity(model) if model is not None else None

    def list(
        self,
        *,
        project_id: UUID | None = None,
        status: ScanStatus | None = None,
    ) -> list[Scan]:
        query = select(ScanModel)
        if project_id is not None:
            query = query.where(ScanModel.project_id == project_id)
        if status is not None:
            query = query.where(ScanModel.status == status.value)
        models = self._session.scalars(query.order_by(ScanModel.created_at.desc())).all()
        return [_to_entity(model) for model in models]

    def update(self, scan: Scan) -> Scan:
        model = self._session.get(ScanModel, scan.id)
        if model is None:
            raise ValueError("Scan não encontrado na persistência")
        model.status = scan.status.value
        model.attempts = scan.attempts
        model.checks_executed = scan.checks_executed
        model.execution_note = scan.execution_note
        model.started_at = scan.started_at
        model.finished_at = scan.finished_at
        model.failure_reason = scan.failure_reason
        model.updated_at = scan.updated_at
        self._session.flush()
        return scan
