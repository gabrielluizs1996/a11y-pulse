from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from a11ypulse.application.projects.use_cases import (
    ApplicationInput,
    CreateProject,
    MonitoredUrlInput,
    ProjectInput,
)
from a11ypulse.domain.projects.entities import Project
from a11ypulse.domain.projects.value_objects import MonitoredUrlValue, UrlEnvironment
from a11ypulse.infrastructure.database import Base
from a11ypulse.infrastructure.projects.models import (
    ApplicationModel,
    MonitoredUrlModel,
    ProjectModel,
)
from a11ypulse.infrastructure.projects.repository import SqlAlchemyProjectRepository


def _project_input(name: str = "Site") -> ProjectInput:
    return ProjectInput(
        name=name,
        applications=(
            ApplicationInput(
                name="Público",
                monitored_urls=(
                    MonitoredUrlInput("HTTP://Example.com", UrlEnvironment.PRODUCTION),
                ),
            ),
        ),
    )


def test_create_and_get_preserve_entities(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = CreateProject(repository).execute(_project_input())
        session.commit()

    with session_factory() as session:
        loaded = SqlAlchemyProjectRepository(session).get(project.id)

    assert loaded is not None
    assert loaded.id == project.id
    assert loaded.name == "Site"
    assert len(loaded.applications) == 1
    application = loaded.applications[0]
    assert application.project_id == loaded.id
    assert len(application.monitored_urls) == 1
    monitored = application.monitored_urls[0]
    assert monitored.application_id == application.id
    assert str(monitored.url) == "http://example.com/"
    assert monitored.environment is UrlEnvironment.PRODUCTION


def test_list_returns_all_projects_sorted(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        CreateProject(repository).execute(_project_input("Zebra"))
        CreateProject(repository).execute(_project_input("Alfa"))
        session.commit()

    with session_factory() as session:
        names = [project.name for project in SqlAlchemyProjectRepository(session).list()]

    assert names == ["Alfa", "Zebra"]


def test_update_persists_rename_and_description(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = CreateProject(repository).execute(_project_input())
        session.commit()

    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = repository.get(project.id)
        assert project is not None
        project.rename("Novo nome")
        project.description = "Descrição"
        updated = repository.update(project)
        session.commit()

    with session_factory() as session:
        reloaded = SqlAlchemyProjectRepository(session).get(updated.id)

    assert reloaded is not None
    assert reloaded.name == "Novo nome"
    assert reloaded.description == "Descrição"


def test_update_missing_project_raises(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        project = Project(name="Inexistente")
        with pytest.raises(ValueError):
            SqlAlchemyProjectRepository(session).update(project)


def test_deactivate_keeps_record(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = CreateProject(repository).execute(_project_input())
        session.commit()

    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        deactivated = repository.deactivate(project.id)
        session.commit()

    assert deactivated is not None
    assert deactivated.active is False

    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        assert repository.get(project.id) is not None
        assert len(repository.list()) == 1
        assert repository.deactivate(uuid4()) is None


def test_name_exists_is_case_insensitive(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        CreateProject(repository).execute(_project_input("Site"))
        session.commit()

    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        assert repository.name_exists(" site ") is True
        assert repository.name_exists("Outro") is False


def test_url_exists_uses_canonical_url_and_environment(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = CreateProject(repository).execute(_project_input())
        session.commit()
        application_id = project.applications[0].id

    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        assert (
            repository.url_exists(
                application_id=application_id,
                url="http://example.com/",
                environment=UrlEnvironment.PRODUCTION,
            )
            is True
        )
        assert (
            repository.url_exists(
                application_id=application_id,
                url="http://example.com/",
                environment=UrlEnvironment.STAGING,
            )
            is False
        )


def test_duplicate_project_name_violates_constraint(session_factory: sessionmaker[Session]) -> None:
    now = datetime.now(UTC)
    with session_factory() as session:
        session.add(
            ProjectModel(
                id=uuid4(),
                name="Site",
                active=True,
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            ProjectModel(
                id=uuid4(),
                name="Site",
                active=True,
                created_at=now,
                updated_at=now,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()


def test_invalid_environment_violates_check_constraint(
    session_factory: sessionmaker[Session],
) -> None:
    now = datetime.now(UTC)
    with session_factory() as session:
        project = ProjectModel(id=uuid4(), name="Site", active=True, created_at=now, updated_at=now)
        session.add(project)
        session.flush()
        application = ApplicationModel(
            id=uuid4(),
            project_id=project.id,
            name="Público",
            active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(application)
        session.flush()
        session.add(
            MonitoredUrlModel(
                id=uuid4(),
                application_id=application.id,
                url="https://example.com/",
                environment="invalido",
                active=True,
                created_at=now,
                updated_at=now,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()


def test_metadata_uses_naming_convention() -> None:
    names = {
        constraint.name
        for table in Base.metadata.tables.values()
        for constraint in table.constraints
    }

    assert "pk_projects" in names
    assert "uq_projects_name" in names
    assert "fk_applications_project_id_projects" in names
    assert "ck_monitored_urls_environment_values" in names
    assert "uq_monitored_urls_application_id" in names


def test_monitored_url_value_roundtrip_from_database(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        repository = SqlAlchemyProjectRepository(session)
        project = CreateProject(repository).execute(_project_input())
        session.commit()

    with session_factory() as session:
        loaded = SqlAlchemyProjectRepository(session).get(project.id)

    assert loaded is not None
    assert isinstance(loaded.applications[0].monitored_urls[0].url, MonitoredUrlValue)
