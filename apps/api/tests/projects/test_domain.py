from datetime import UTC, datetime
from uuid import uuid4

import pytest

from a11ypulse.domain.projects.entities import Application, MonitoredUrl, Project
from a11ypulse.domain.projects.rules import (
    DomainValidationError,
    ensure_unique_monitored_urls,
    ensure_unique_names,
    normalize_name,
    validate_monitored_url,
)
from a11ypulse.domain.projects.value_objects import MonitoredUrlValue, UrlEnvironment


def test_normalize_name_strips_and_rejects_empty() -> None:
    assert normalize_name("  Projeto  ") == "Projeto"

    with pytest.raises(DomainValidationError):
        normalize_name("   ")


def test_ensure_unique_names_ignores_case_and_surrounding_spaces() -> None:
    ensure_unique_names(["Painel", "Relatórios"])

    with pytest.raises(DomainValidationError):
        ensure_unique_names(["Painel", " painel "], field_name="nome da aplicação")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("HTTP://Example.COM", "http://example.com/"),
        ("https://example.com:443/path?q=1#fragmento", "https://example.com/path?q=1"),
        ("http://8.8.8.8/dns", "http://8.8.8.8/dns"),
    ],
)
def test_validate_monitored_url_canonicalizes_public_urls(raw: str, expected: str) -> None:
    assert validate_monitored_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "ftp://example.com",
        "http:example.com",
        "http://user:password@example.com",
        "http://localhost",
        "http://127.0.0.1",
        "http://10.0.0.1",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]",
        "http://[::1",
        "http://.",
        "http://metadata.google.internal",
        "http://example.com:70000",
        r"http://example\.com",
    ],
)
def test_validate_monitored_url_rejects_unsafe_or_invalid_urls(raw: str) -> None:
    with pytest.raises(DomainValidationError):
        validate_monitored_url(raw)


def test_monitored_url_value_is_immutable_and_canonical() -> None:
    value = MonitoredUrlValue("HTTP://EXAMPLE.com")

    assert str(value) == "http://example.com/"


def test_url_environment_values_are_stable() -> None:
    assert [environment.value for environment in UrlEnvironment] == [
        "production",
        "staging",
        "development",
    ]


def test_project_normalizes_fields_and_collects_applications() -> None:
    project = Project("  Site institucional  ", description="  Monitoramento  ")
    application = Application("Público", project_id=project.id)

    project.add_application(application)

    assert project.name == "Site institucional"
    assert project.description == "Monitoramento"
    assert application.project_id == project.id
    assert project.applications == [application]


def test_project_rejects_duplicate_application_names() -> None:
    project = Project("Site")
    project.add_application(Application("Painel", project_id=project.id))

    with pytest.raises(DomainValidationError):
        project.add_application(Application(" painel ", project_id=project.id))


def test_application_accepts_same_url_in_distinct_environments() -> None:
    application = Application("Site", project_id=uuid4())
    production = MonitoredUrl.from_url(
        "HTTP://Example.com", UrlEnvironment.PRODUCTION, application.id
    )
    staging = MonitoredUrl.from_url("http://example.com/", UrlEnvironment.STAGING, application.id)

    application.add_monitored_url(production)
    application.add_monitored_url(staging)

    assert application.monitored_urls == [production, staging]


def test_application_rejects_duplicate_url_for_same_environment() -> None:
    application = Application("Site", project_id=uuid4())
    first = MonitoredUrl.from_url("http://example.com", UrlEnvironment.PRODUCTION, application.id)
    duplicate = MonitoredUrl.from_url(
        "HTTP://EXAMPLE.com/", UrlEnvironment.PRODUCTION, application.id
    )
    application.add_monitored_url(first)

    with pytest.raises(DomainValidationError):
        application.add_monitored_url(duplicate)


def test_ensure_unique_monitored_urls_checks_canonical_form() -> None:
    ensure_unique_monitored_urls(
        [
            ("http://example.com", UrlEnvironment.PRODUCTION.value),
            ("http://example.com/", UrlEnvironment.STAGING.value),
        ]
    )

    with pytest.raises(DomainValidationError):
        ensure_unique_monitored_urls(
            [
                ("http://example.com", UrlEnvironment.PRODUCTION.value),
                ("HTTP://EXAMPLE.com/", UrlEnvironment.PRODUCTION.value),
            ]
        )


def test_deactivate_preserves_history_and_updates_timestamp() -> None:
    early = datetime(1970, 1, 1, tzinfo=UTC)
    project = Project("Site", created_at=early, updated_at=early)

    project.deactivate()

    assert project.active is False
    assert project.created_at == early
    assert project.updated_at > early


def test_rename_and_deactivate_keep_entity_invariants() -> None:
    early = datetime(1970, 1, 1, tzinfo=UTC)
    project = Project("Site", created_at=early, updated_at=early)
    application = Application("Painel", project_id=project.id, created_at=early, updated_at=early)
    monitored = MonitoredUrl.from_url(
        "http://example.com", UrlEnvironment.PRODUCTION, application.id
    )
    monitored.created_at = early
    monitored.updated_at = early

    project.rename(" Novo nome ")
    application.rename(" Novo painel ")
    application.deactivate()
    monitored.deactivate()

    assert project.name == "Novo nome"
    assert project.updated_at > early
    assert application.name == "Novo painel"
    assert application.active is False
    assert application.updated_at > early
    assert monitored.active is False
    assert monitored.updated_at > early
