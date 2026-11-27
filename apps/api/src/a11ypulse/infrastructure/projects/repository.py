from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import Select

from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import MonitoredUrlValue, UrlEnvironment
from a11ypulse.infrastructure.projects.models import (
    ApplicationModel,
    MonitoredUrlModel,
    ProjectModel,
)


def _project_query() -> Select[ProjectModel]:
    return (
        select(ProjectModel)
        .options(
            selectinload(ProjectModel.applications).selectinload(ApplicationModel.monitored_urls)
        )
        .order_by(ProjectModel.name)
    )


def _to_model(project: Project) -> ProjectModel:
    return ProjectModel(
        id=project.id,
        name=project.name,
        description=project.description,
        active=project.active,
        created_at=project.created_at,
        updated_at=project.updated_at,
        applications=[
            ApplicationModel(
                id=application.id,
                project_id=application.project_id,
                name=application.name,
                active=application.active,
                created_at=application.created_at,
                updated_at=application.updated_at,
                monitored_urls=[
                    MonitoredUrlModel(
                        id=url.id,
                        application_id=url.application_id,
                        url=str(url.url),
                        environment=url.environment.value,
                        active=url.active,
                        created_at=url.created_at,
                        updated_at=url.updated_at,
                    )
                    for url in application.monitored_urls
                ],
            )
            for application in project.applications
        ],
    )


def _to_entity(model: ProjectModel) -> Project:
    project = Project(
        id=model.id,
        name=model.name,
        description=model.description,
        active=model.active,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )
    for application_model in model.applications:
        application = Application(
            id=application_model.id,
            project_id=application_model.project_id,
            name=application_model.name,
            active=application_model.active,
            created_at=application_model.created_at,
            updated_at=application_model.updated_at,
        )
        for url_model in application_model.monitored_urls:
            application.monitored_urls.append(
                MonitoredUrl(
                    id=url_model.id,
                    application_id=url_model.application_id,
                    url=MonitoredUrlValue(url_model.url),
                    environment=UrlEnvironment(url_model.environment),
                    active=url_model.active,
                    created_at=url_model.created_at,
                    updated_at=url_model.updated_at,
                )
            )
        project.applications.append(application)
    return project


class SqlAlchemyProjectRepository:
    """Implementação da porta `ProjectRepository` com SQLAlchemy 2.x."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, project: Project) -> Project:
        self._session.add(_to_model(project))
        self._session.flush()
        return project

    def get(self, project_id: UUID) -> Project | None:
        model = self._session.scalar(_project_query().where(ProjectModel.id == project_id))
        return _to_entity(model) if model is not None else None

    def list(self) -> list[Project]:
        models = self._session.scalars(_project_query()).all()
        return [_to_entity(model) for model in models]

    def update(self, project: Project) -> Project:
        model = self._session.get(ProjectModel, project.id)
        if model is None:
            raise ValueError("Projeto não encontrado na persistência")
        model.name = project.name
        model.description = project.description
        model.active = project.active
        model.updated_at = project.updated_at
        self._session.flush()
        return project

    def deactivate(self, project_id: UUID) -> Project | None:
        model = self._session.scalar(_project_query().where(ProjectModel.id == project_id))
        if model is None:
            return None
        model.active = False
        model.updated_at = datetime.now(UTC)
        self._session.flush()
        return _to_entity(model)

    def name_exists(self, name: str) -> bool:
        found = self._session.scalar(
            select(ProjectModel.id).where(func.lower(ProjectModel.name) == name.strip().casefold())
        )
        return found is not None

    def url_exists(
        self,
        *,
        application_id: UUID,
        url: str,
        environment: UrlEnvironment,
    ) -> bool:
        found = self._session.scalar(
            select(MonitoredUrlModel.id)
            .join(ApplicationModel)
            .where(
                ApplicationModel.id == application_id,
                MonitoredUrlModel.url == url,
                MonitoredUrlModel.environment == environment.value,
            )
        )
        return found is not None
