from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan
from a11ypulse.domain.scans.rules import ScanPayloadError, normalize_idempotency_key
from a11ypulse.domain.scans.value_objects import ScanStatus


class ScanCreate(BaseModel):
    project_id: UUID
    monitored_url_id: UUID
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("idempotency_key")
    @classmethod
    def validate_key(cls, value: str | None) -> str | None:
        try:
            return normalize_idempotency_key(value)
        except ScanPayloadError as exc:
            raise ValueError(str(exc)) from exc


class ScanResponse(BaseModel):
    id: UUID
    job_id: UUID
    project_id: UUID
    application_id: UUID
    monitored_url_id: UUID
    url: str
    environment: UrlEnvironment
    status: ScanStatus
    correlation_id: str
    idempotency_key: str | None
    attempts: int
    checks_executed: int
    execution_note: str | None
    started_at: datetime | None
    finished_at: datetime | None
    failure_reason: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Scan) -> ScanResponse:
        return cls(
            id=entity.id,
            job_id=entity.job_id,
            project_id=entity.project_id,
            application_id=entity.application_id,
            monitored_url_id=entity.monitored_url_id,
            url=entity.url,
            environment=entity.environment,
            status=entity.status,
            correlation_id=entity.correlation_id,
            idempotency_key=entity.idempotency_key,
            attempts=entity.attempts,
            checks_executed=entity.checks_executed,
            execution_note=entity.execution_note,
            started_at=entity.started_at,
            finished_at=entity.finished_at,
            failure_reason=entity.failure_reason,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
