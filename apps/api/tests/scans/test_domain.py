from uuid import UUID, uuid4

import pytest

from a11ypulse.domain.projects.rules import DomainValidationError
from a11ypulse.domain.projects.value_objects import UrlEnvironment
from a11ypulse.domain.scans.entities import Scan, ScanJob, ScanRequest
from a11ypulse.domain.scans.rules import (
    ScanPayloadError,
    ScanTransitionError,
    ensure_valid_transition,
    is_terminal,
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


def _request(**overrides: object) -> ScanRequest:
    values: dict[str, object] = {
        "project_id": uuid4(),
        "application_id": uuid4(),
        "monitored_url_id": uuid4(),
        "url": "HTTP://Example.com",
        "environment": UrlEnvironment.PRODUCTION,
        "correlation_id": "req-123",
        "idempotency_key": None,
    }
    values.update(overrides)
    return ScanRequest.create(**values)  # type: ignore[arg-type]


def test_scan_status_values_are_stable() -> None:
    assert [status.value for status in ScanStatus] == [
        "queued",
        "running",
        "completed",
        "failed",
    ]


def test_scan_target_canonicalizes_url() -> None:
    target = ScanTarget(url=" HTTP://Example.com ", environment=UrlEnvironment.STAGING)

    assert target.url == "http://example.com/"
    assert target.environment is UrlEnvironment.STAGING


def test_scan_target_rejects_unsafe_url() -> None:
    with pytest.raises(DomainValidationError, match="não é permitido"):
        ScanTarget(url="http://localhost/admin", environment=UrlEnvironment.PRODUCTION)


def test_execution_result_rejects_negative_checks_and_empty_note() -> None:
    with pytest.raises(ValueError, match="negativo"):
        ScanExecutionResult(checks_executed=-1, note="ok")
    with pytest.raises(ValueError, match="vazia"):
        ScanExecutionResult(checks_executed=0, note="  ")


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ScanStatus.QUEUED, ScanStatus.RUNNING),
        (ScanStatus.QUEUED, ScanStatus.FAILED),
        (ScanStatus.RUNNING, ScanStatus.COMPLETED),
        (ScanStatus.RUNNING, ScanStatus.FAILED),
    ],
)
def test_allowed_transitions(current: ScanStatus, target: ScanStatus) -> None:
    ensure_valid_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ScanStatus.QUEUED, ScanStatus.COMPLETED),
        (ScanStatus.RUNNING, ScanStatus.QUEUED),
        (ScanStatus.COMPLETED, ScanStatus.RUNNING),
        (ScanStatus.FAILED, ScanStatus.QUEUED),
        (ScanStatus.COMPLETED, ScanStatus.FAILED),
    ],
)
def test_invalid_transitions(current: ScanStatus, target: ScanStatus) -> None:
    with pytest.raises(ScanTransitionError):
        ensure_valid_transition(current, target)


def test_terminal_statuses() -> None:
    assert is_terminal(ScanStatus.COMPLETED)
    assert is_terminal(ScanStatus.FAILED)
    assert not is_terminal(ScanStatus.QUEUED)
    assert not is_terminal(ScanStatus.RUNNING)


def test_normalize_correlation_accepts_safe_value_and_replaces_unsafe() -> None:
    assert normalize_correlation(" req.abc-1 ") == "req.abc-1"
    assert UUID(normalize_correlation("inválido\ncom quebra"))


def test_normalize_idempotency_key() -> None:
    assert normalize_idempotency_key(None) is None
    assert normalize_idempotency_key("   ") is None
    assert normalize_idempotency_key(" exec:2026-11-27 ") == "exec:2026-11-27"
    with pytest.raises(ScanPayloadError, match="caracteres inválidos"):
        normalize_idempotency_key("chave com espaço")


def test_normalize_failure_reason() -> None:
    assert normalize_failure_reason("   ") == "Falha não informada"
    assert normalize_failure_reason("  timeout  ") == "timeout"
    assert len(normalize_failure_reason("x" * 2000)) == 1000


def test_job_id_is_deterministic_only_with_idempotency_key() -> None:
    keyed = new_job_id("exec:1")
    assert keyed == new_job_id("exec:1")
    assert keyed != new_job_id("exec:2")
    assert new_job_id(None) != new_job_id(None)
    assert new_scan_id(keyed) == new_scan_id(keyed)


def test_scan_request_validates_and_derives_ids() -> None:
    request = _request(idempotency_key="exec:42")

    assert request.url == "http://example.com/"
    assert request.correlation_id == "req-123"
    assert request.idempotency_key == "exec:42"
    assert request.job_id == new_job_id("exec:42")


def test_scan_from_request_starts_queued() -> None:
    request = _request()
    scan = Scan.from_request(request)

    assert scan.id == new_scan_id(request.job_id)
    assert scan.job_id == request.job_id
    assert scan.project_id == request.project_id
    assert scan.monitored_url_id == request.monitored_url_id
    assert scan.correlation_id == request.correlation_id
    assert scan.status is ScanStatus.QUEUED
    assert scan.attempts == 0
    assert scan.started_at is None
    assert scan.finished_at is None


def test_scan_lifecycle_records_duration_fields() -> None:
    scan = Scan.from_request(_request())
    before = scan.updated_at

    scan.start()
    assert scan.status is ScanStatus.RUNNING
    assert scan.started_at is not None
    assert scan.attempts == 1
    assert scan.updated_at >= before

    scan.complete(ScanExecutionResult(checks_executed=3, note="  verificações  "))
    assert scan.status is ScanStatus.COMPLETED
    assert scan.checks_executed == 3
    assert scan.execution_note == "verificações"
    assert scan.finished_at is not None


@pytest.mark.parametrize("status", [ScanStatus.QUEUED, ScanStatus.RUNNING])
def test_scan_can_fail_before_completion(status: ScanStatus) -> None:
    scan = Scan.from_request(_request())
    if status is ScanStatus.RUNNING:
        scan.start()

    scan.fail("  timeout  ")

    assert scan.status is ScanStatus.FAILED
    assert scan.failure_reason == "timeout"
    assert scan.finished_at is not None


def test_terminal_scan_cannot_transition_again() -> None:
    scan = Scan.from_request(_request())
    scan.start()
    scan.complete(ScanExecutionResult(checks_executed=0, note="sem verificações"))

    with pytest.raises(ScanTransitionError):
        scan.fail("tarde demais")


def test_scan_job_payload_roundtrip() -> None:
    scan = Scan.from_request(_request())
    job = ScanJob.from_scan(scan)
    payload = job.to_dict()

    assert payload == {
        "version": 1,
        "job_id": str(scan.job_id),
        "scan_id": str(scan.id),
        "correlation_id": scan.correlation_id,
    }
    assert ScanJob.from_dict(payload) == job


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"version": 2}, "Versão"),
        ({"version": 1}, "job_id"),
        ({"version": 1, "job_id": str(uuid4()), "scan_id": str(uuid4())}, "correlation_id"),
        (
            {
                "version": 1,
                "job_id": "não-uuid",
                "scan_id": str(uuid4()),
                "correlation_id": "req",
            },
            "job_id",
        ),
    ],
)
def test_scan_job_rejects_invalid_payload(payload: dict[str, object], message: str) -> None:
    with pytest.raises(ScanPayloadError, match=message):
        ScanJob.from_dict(payload)
