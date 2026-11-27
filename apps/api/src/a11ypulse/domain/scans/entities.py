from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.rules import (
    ScanPayloadError,
    ensure_valid_transition,
    new_job_id,
    new_scan_id,
    normalize_correlation,
    normalize_failure_reason,
    normalize_idempotency_key,
)
from a11ypulse.domain.scans.value_objects import (
    ScanExecutionResult,
    ScanStatus,
    ScanTarget,
)

_PAYLOAD_VERSION = 1


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class ScanRequest:
    job_id: UUID
    project_id: UUID
    application_id: UUID
    monitored_url_id: UUID
    url: str
    environment: UrlEnvironment
    correlation_id: str
    idempotency_key: str | None = None

    @classmethod
    def create(
        cls,
        *,
        project_id: UUID,
        application_id: UUID,
        monitored_url_id: UUID,
        url: str,
        environment: UrlEnvironment,
        correlation_id: str | None,
        idempotency_key: str | None = None,
    ) -> ScanRequest:
        key = normalize_idempotency_key(idempotency_key)
        target = ScanTarget(url=url, environment=environment)
        return cls(
            job_id=new_job_id(key),
            project_id=project_id,
            application_id=application_id,
            monitored_url_id=monitored_url_id,
            url=target.url,
            environment=target.environment,
            correlation_id=normalize_correlation(correlation_id),
            idempotency_key=key,
        )


@dataclass(slots=True)
class Scan:
    id: UUID
    job_id: UUID
    project_id: UUID
    application_id: UUID
    monitored_url_id: UUID
    url: str
    environment: UrlEnvironment
    correlation_id: str
    status: ScanStatus = ScanStatus.QUEUED
    idempotency_key: str | None = None
    attempts: int = 0
    checks_executed: int = 0
    execution_note: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    failure_reason: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    @classmethod
    def from_request(cls, request: ScanRequest) -> Scan:
        return cls(
            id=new_scan_id(request.job_id),
            job_id=request.job_id,
            project_id=request.project_id,
            application_id=request.application_id,
            monitored_url_id=request.monitored_url_id,
            url=request.url,
            environment=request.environment,
            correlation_id=request.correlation_id,
            idempotency_key=request.idempotency_key,
        )

    def start(self) -> None:
        ensure_valid_transition(self.status, ScanStatus.RUNNING)
        self.status = ScanStatus.RUNNING
        self.started_at = _utc_now()
        self.attempts += 1
        self.touch()

    def complete(self, result: ScanExecutionResult) -> None:
        ensure_valid_transition(self.status, ScanStatus.COMPLETED)
        self.status = ScanStatus.COMPLETED
        self.checks_executed = result.checks_executed
        self.execution_note = result.note
        self.finished_at = _utc_now()
        self.touch()

    def fail(self, reason: str) -> None:
        ensure_valid_transition(self.status, ScanStatus.FAILED)
        self.status = ScanStatus.FAILED
        self.failure_reason = normalize_failure_reason(reason)
        self.finished_at = _utc_now()
        self.touch()

    def touch(self) -> None:
        self.updated_at = _utc_now()


@dataclass(frozen=True, slots=True)
class ScanJob:
    job_id: UUID
    scan_id: UUID
    correlation_id: str
    version: int = _PAYLOAD_VERSION

    @classmethod
    def from_scan(cls, scan: Scan) -> ScanJob:
        return cls(
            job_id=scan.job_id,
            scan_id=scan.id,
            correlation_id=scan.correlation_id,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "job_id": str(self.job_id),
            "scan_id": str(self.scan_id),
            "correlation_id": self.correlation_id,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> ScanJob:
        if payload.get("version") != _PAYLOAD_VERSION:
            raise ScanPayloadError("Versão do payload de Scan desconhecida")

        def parse_uuid(key: str) -> UUID:
            value = payload.get(key)
            if not isinstance(value, str):
                raise ScanPayloadError(f"Campo {key} é obrigatório")
            try:
                return UUID(value)
            except ValueError as exc:
                raise ScanPayloadError(f"Campo {key} não é um UUID válido") from exc

        job_id = parse_uuid("job_id")
        scan_id = parse_uuid("scan_id")
        correlation = payload.get("correlation_id")
        if not isinstance(correlation, str) or not correlation:
            raise ScanPayloadError("Campo correlation_id é obrigatório")
        return cls(
            job_id=job_id,
            scan_id=scan_id,
            correlation_id=normalize_correlation(correlation),
        )
