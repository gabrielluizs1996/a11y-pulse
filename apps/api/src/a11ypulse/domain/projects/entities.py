from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from a11ypulse.domain.projects.rules import (
    ensure_unique_monitored_urls,
    ensure_unique_names,
    normalize_name,
)
from a11ypulse.domain.projects.value_objects import MonitoredUrlValue, UrlEnvironment


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class Project:
    name: str
    description: str | None = None
    id: UUID = field(default_factory=uuid4)
    active: bool = True
    applications: list[Application] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.name = normalize_name(self.name, field_name="nome do projeto")
        if self.description is not None:
            self.description = self.description.strip() or None

    def add_application(self, application: Application) -> None:
        names = [item.name for item in self.applications]
        names.append(application.name)
        ensure_unique_names(names, field_name="nome da aplicação")
        self.applications.append(application)
        self.touch()

    def rename(self, name: str) -> None:
        self.name = normalize_name(name, field_name="nome do projeto")
        self.touch()

    def deactivate(self) -> None:
        self.active = False
        self.touch()

    def touch(self) -> None:
        self.updated_at = _utc_now()


@dataclass(slots=True)
class Application:
    name: str
    project_id: UUID
    id: UUID = field(default_factory=uuid4)
    active: bool = True
    monitored_urls: list[MonitoredUrl] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.name = normalize_name(self.name, field_name="nome da aplicação")

    def add_monitored_url(self, monitored_url: MonitoredUrl) -> None:
        entries = [(str(item.url), item.environment.value) for item in self.monitored_urls]
        entries.append((str(monitored_url.url), monitored_url.environment.value))
        ensure_unique_monitored_urls(entries)
        self.monitored_urls.append(monitored_url)
        self.touch()

    def rename(self, name: str) -> None:
        self.name = normalize_name(name, field_name="nome da aplicação")
        self.touch()

    def deactivate(self) -> None:
        self.active = False
        self.touch()

    def touch(self) -> None:
        self.updated_at = _utc_now()


@dataclass(slots=True)
class MonitoredUrl:
    url: MonitoredUrlValue
    environment: UrlEnvironment
    application_id: UUID
    id: UUID = field(default_factory=uuid4)
    active: bool = True
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    @classmethod
    def from_url(cls, url: str, environment: UrlEnvironment, application_id: UUID) -> MonitoredUrl:
        return cls(
            url=MonitoredUrlValue(url),
            environment=environment,
            application_id=application_id,
        )

    def deactivate(self) -> None:
        self.active = False
        self.updated_at = _utc_now()
