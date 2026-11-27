from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from a11ypulse.domain.projects.rules import validate_monitored_url
from a11ypulse.domain.projects.value_objects import UrlEnvironment


class ScanStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ScanTarget:
    url: str
    environment: UrlEnvironment

    def __post_init__(self) -> None:
        object.__setattr__(self, "url", validate_monitored_url(self.url))


@dataclass(frozen=True, slots=True)
class ScanExecutionResult:
    checks_executed: int
    note: str

    def __post_init__(self) -> None:
        if self.checks_executed < 0:
            raise ValueError("checks_executed não pode ser negativo")
        note = self.note.strip()
        if not note:
            raise ValueError("nota da execução não pode ser vazia")
        object.__setattr__(self, "note", note)
