from __future__ import annotations

import re
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from a11ypulse.domain.correlation import normalize_correlation_id
from a11ypulse.domain.scans.value_objects import ScanStatus

_IDEMPOTENCY_KEY_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,128}")
_JOB_ID_NAMESPACE_TEXT = "a11ypulse:scan:job:"
_SCAN_ID_NAMESPACE_TEXT = "a11ypulse:scan:id:"
_ALLOWED_TRANSITIONS = {
    ScanStatus.QUEUED: frozenset({ScanStatus.RUNNING, ScanStatus.FAILED}),
    ScanStatus.RUNNING: frozenset({ScanStatus.COMPLETED, ScanStatus.FAILED}),
    ScanStatus.COMPLETED: frozenset(),
    ScanStatus.FAILED: frozenset(),
}
_TERMINAL_STATUSES = frozenset({ScanStatus.COMPLETED, ScanStatus.FAILED})


class ScanTransitionError(ValueError):
    """Transição de status inválida para um Scan."""


class ScanPayloadError(ValueError):
    """Payload de job inválido ou com versão desconhecida."""


def is_terminal(status: ScanStatus) -> bool:
    return status in _TERMINAL_STATUSES


def ensure_valid_transition(current: ScanStatus, target: ScanStatus) -> None:
    if target not in _ALLOWED_TRANSITIONS[current]:
        raise ScanTransitionError(
            f"Transição de {current.value} para {target.value} não é permitida"
        )


def normalize_correlation(value: str | None) -> str:
    return normalize_correlation_id(value)


def normalize_idempotency_key(value: str | None) -> str | None:
    if value is None:
        return None
    key = value.strip()
    if not key:
        return None
    if not _IDEMPOTENCY_KEY_PATTERN.fullmatch(key):
        raise ScanPayloadError("Chave de idempotência contém caracteres inválidos")
    return key


def normalize_failure_reason(value: str) -> str:
    reason = value.strip()
    if not reason:
        return "Falha não informada"
    return reason[:1000]


def new_job_id(idempotency_key: str | None) -> UUID:
    if idempotency_key is None:
        return uuid4()
    return uuid5(NAMESPACE_URL, f"{_JOB_ID_NAMESPACE_TEXT}{idempotency_key}")


def new_scan_id(job_id: UUID) -> UUID:
    return uuid5(NAMESPACE_URL, f"{_SCAN_ID_NAMESPACE_TEXT}{job_id}")
