from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment


class MonitoredUrlCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    environment: UrlEnvironment


class ApplicationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    monitored_urls: list[MonitoredUrlCreate] = Field(default_factory=list)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    applications: list[ApplicationCreate] = Field(default_factory=list)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class MonitoredUrlResponse(BaseModel):
    id: UUID
    url: str
    environment: UrlEnvironment
    active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: MonitoredUrl) -> MonitoredUrlResponse:
        return cls(
            id=entity.id,
            url=str(entity.url),
            environment=entity.environment,
            active=entity.active,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class ApplicationResponse(BaseModel):
    id: UUID
    project_id: UUID
    name: str
    active: bool
    created_at: datetime
    updated_at: datetime
    monitored_urls: list[MonitoredUrlResponse]

    @classmethod
    def from_entity(cls, entity: Application) -> ApplicationResponse:
        return cls(
            id=entity.id,
            project_id=entity.project_id,
            name=entity.name,
            active=entity.active,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            monitored_urls=[
                MonitoredUrlResponse.from_entity(item) for item in entity.monitored_urls
            ],
        )


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    active: bool
    created_at: datetime
    updated_at: datetime
    applications: list[ApplicationResponse]

    @classmethod
    def from_entity(cls, entity: Project) -> ProjectResponse:
        return cls(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            active=entity.active,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            applications=[ApplicationResponse.from_entity(item) for item in entity.applications],
        )
