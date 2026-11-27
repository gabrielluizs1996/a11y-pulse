from uuid import UUID, uuid4

import pytest

from a11ypulse.application.projects.use_cases import (
    ApplicationInput,
    CreateProject,
    DeactivateProject,
    GetProject,
    ListProjects,
    MonitoredUrlConflictError,
    MonitoredUrlInput,
    ProjectInput,
    ProjectNameConflictError,
    ProjectNotFoundError,
    UpdateProject,
)
from a11ypulse.domain.projects.entities import Project
from a11ypulse.domain.projects.rules import DomainValidationError
from a11ypulse.domain.projects.value_objects import UrlEnvironment


class FakeProjectRepository:
    """Porta em memória: não conhece SQLAlchemy nem HTTP."""

    def __init__(self) -> None:
        self._items: dict[UUID, Project] = {}

    def create(self, project: Project) -> Project:
        self._items[project.id] = project
        return project

    def get(self, project_id: UUID) -> Project | None:
        return self._items.get(project_id)

    def list(self) -> list[Project]:
        return list(self._items.values())

    def update(self, project: Project) -> Project:
        self._items[project.id] = project
        return project

    def deactivate(self, project_id: UUID) -> Project | None:
        project = self._items.get(project_id)
        if project is None:
            return None
        project.deactivate()
        return project

    def name_exists(self, name: str) -> bool:
        return any(item.name.casefold() == name.strip().casefold() for item in self._items.values())

    def url_exists(
        self,
        *,
        application_id: UUID,
        url: str,
        environment: UrlEnvironment,
    ) -> bool:
        return any(
            str(item.url) == url and item.environment is environment
            for project in self._items.values()
            for application in project.applications
            if application.id == application_id
            for item in application.monitored_urls
        )


def test_create_project_builds_entities_from_input() -> None:
    repository = FakeProjectRepository()
    use_case = CreateProject(repository)

    project = use_case.execute(
        ProjectInput(
            name="  Site institucional  ",
            description=" Monitoramento ",
            applications=(
                ApplicationInput(
                    name="Público",
                    monitored_urls=(
                        MonitoredUrlInput("HTTP://Example.com", UrlEnvironment.PRODUCTION),
                    ),
                ),
            ),
        )
    )

    assert project.name == "Site institucional"
    assert project.description == "Monitoramento"
    assert len(project.applications) == 1
    application = project.applications[0]
    assert application.project_id == project.id
    assert str(application.monitored_urls[0].url) == "http://example.com/"
    assert repository.get(project.id) is project


def test_create_project_rejects_duplicate_name() -> None:
    repository = FakeProjectRepository()
    CreateProject(repository).execute(ProjectInput(name="Site"))

    with pytest.raises(ProjectNameConflictError):
        CreateProject(repository).execute(ProjectInput(name=" site "))


def test_create_project_rejects_duplicate_url_in_same_application_environment() -> None:
    repository = FakeProjectRepository()
    application = ApplicationInput(
        name="Público",
        monitored_urls=(
            MonitoredUrlInput("http://example.com", UrlEnvironment.PRODUCTION),
            MonitoredUrlInput("HTTP://EXAMPLE.com/", UrlEnvironment.PRODUCTION),
        ),
    )

    with pytest.raises(DomainValidationError):
        CreateProject(repository).execute(ProjectInput(name="Site", applications=(application,)))


def test_create_project_rejects_url_already_persisted_for_application() -> None:
    class RepositoryWithExistingUrl(FakeProjectRepository):
        def url_exists(
            self,
            *,
            application_id: UUID,
            url: str,
            environment: UrlEnvironment,
        ) -> bool:
            return url == "http://example.com/" and environment is UrlEnvironment.PRODUCTION

    with pytest.raises(MonitoredUrlConflictError):
        CreateProject(RepositoryWithExistingUrl()).execute(
            ProjectInput(
                name="Site",
                applications=(
                    ApplicationInput(
                        name="Público",
                        monitored_urls=(
                            MonitoredUrlInput("http://example.com", UrlEnvironment.PRODUCTION),
                        ),
                    ),
                ),
            )
        )


def test_create_project_propagates_domain_validation_error() -> None:
    with pytest.raises(DomainValidationError):
        CreateProject(FakeProjectRepository()).execute(
            ProjectInput(
                name="Site",
                applications=(
                    ApplicationInput(
                        name="Público",
                        monitored_urls=(
                            MonitoredUrlInput("http://localhost", UrlEnvironment.PRODUCTION),
                        ),
                    ),
                ),
            )
        )


def test_list_and_get_projects() -> None:
    repository = FakeProjectRepository()
    project = CreateProject(repository).execute(ProjectInput(name="Site"))

    assert ListProjects(repository).execute() == [project]
    assert GetProject(repository).execute(project.id) is project


def test_get_missing_project_raises_not_found() -> None:
    with pytest.raises(ProjectNotFoundError):
        GetProject(FakeProjectRepository()).execute(uuid4())


def test_update_project_renames_and_changes_description() -> None:
    repository = FakeProjectRepository()
    project = CreateProject(repository).execute(ProjectInput(name="Site"))

    updated = UpdateProject(repository).execute(
        project.id, name=" Novo nome ", description="  Nova descrição  "
    )

    assert updated.name == "Novo nome"
    assert updated.description == "Nova descrição"
    assert repository.get(project.id) is updated


def test_update_project_rejects_duplicate_name() -> None:
    repository = FakeProjectRepository()
    CreateProject(repository).execute(ProjectInput(name="Primeiro"))
    second = CreateProject(repository).execute(ProjectInput(name="Segundo"))

    with pytest.raises(ProjectNameConflictError):
        UpdateProject(repository).execute(second.id, name="primeiro")


def test_update_missing_project_raises_not_found() -> None:
    with pytest.raises(ProjectNotFoundError):
        UpdateProject(FakeProjectRepository()).execute(uuid4(), name="Site")


def test_deactivate_project_preserves_record() -> None:
    repository = FakeProjectRepository()
    project = CreateProject(repository).execute(ProjectInput(name="Site"))

    deactivated = DeactivateProject(repository).execute(project.id)

    assert deactivated.active is False
    assert repository.get(project.id) is deactivated
    assert len(ListProjects(repository).execute()) == 1


def test_deactivate_missing_project_raises_not_found() -> None:
    with pytest.raises(ProjectNotFoundError):
        DeactivateProject(FakeProjectRepository()).execute(uuid4())
