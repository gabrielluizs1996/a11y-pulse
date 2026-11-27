from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment


class ProjectApplicationError(Exception):
    """Erro de orquestração, independente de framework ou persistência."""


class ProjectNotFoundError(ProjectApplicationError):
    pass


class ProjectNameConflictError(ProjectApplicationError):
    pass


class MonitoredUrlConflictError(ProjectApplicationError):
    pass


@dataclass(frozen=True, slots=True)
class MonitoredUrlInput:
    url: str
    environment: UrlEnvironment


@dataclass(frozen=True, slots=True)
class ApplicationInput:
    name: str
    monitored_urls: tuple[MonitoredUrlInput, ...] = ()


@dataclass(frozen=True, slots=True)
class ProjectInput:
    name: str
    description: str | None = None
    applications: tuple[ApplicationInput, ...] = ()


class CreateProject:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def execute(self, data: ProjectInput) -> Project:
        if self._repository.name_exists(data.name.strip()):
            raise ProjectNameConflictError("Já existe um projeto com este nome")

        project = Project(name=data.name, description=data.description)
        for application_data in data.applications:
            application = Application(name=application_data.name, project_id=project.id)
            for url_data in application_data.monitored_urls:
                monitored_url = MonitoredUrl.from_url(
                    url_data.url,
                    url_data.environment,
                    application.id,
                )
                if self._repository.url_exists(
                    application_id=application.id,
                    url=str(monitored_url.url),
                    environment=monitored_url.environment,
                ):
                    raise MonitoredUrlConflictError("URL já monitorada neste ambiente")
                application.add_monitored_url(monitored_url)
            project.add_application(application)
        return self._repository.create(project)


class ListProjects:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def execute(self) -> list[Project]:
        return self._repository.list()


class GetProject:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def execute(self, project_id: UUID) -> Project:
        project = self._repository.get(project_id)
        if project is None:
            raise ProjectNotFoundError("Projeto não encontrado")
        return project


class UpdateProject:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def execute(
        self,
        project_id: UUID,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Project:
        project = self._repository.get(project_id)
        if project is None:
            raise ProjectNotFoundError("Projeto não encontrado")

        if name is not None and name.strip().casefold() != project.name.casefold():
            if self._repository.name_exists(name):
                raise ProjectNameConflictError("Já existe um projeto com este nome")
            project.rename(name)
        if description is not None:
            project.description = description.strip() or None
            project.touch()
        return self._repository.update(project)


class DeactivateProject:
    def __init__(self, repository: ProjectRepository) -> None:
        self._repository = repository

    def execute(self, project_id: UUID) -> Project:
        project = self._repository.deactivate(project_id)
        if project is None:
            raise ProjectNotFoundError("Projeto não encontrado")
        return project
