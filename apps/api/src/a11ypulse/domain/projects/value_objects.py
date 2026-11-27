from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from a11ypulse.domain.projects.rules import validate_monitored_url


class UrlEnvironment(StrEnum):
    PRODUCTION = "production"
    STAGING = "staging"
    DEVELOPMENT = "development"


@dataclass(frozen=True, slots=True)
class MonitoredUrlValue:
    value: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", validate_monitored_url(self.value))

    def __str__(self) -> str:
        return self.value
