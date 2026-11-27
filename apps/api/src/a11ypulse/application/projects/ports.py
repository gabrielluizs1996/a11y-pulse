from __future__ import annotations

from typing import Protocol
from uuid import UUID

from a11ypulse.domain.projects.entities import Project
from a11ypulse.domain.projects.value_objects import UrlEnvironment


class ProjectRepository(Protocol):
    """Persistência do módulo `projects`, sem detalhes de banco de dados."""

    def create(self, project: Project) -> Project: ...

    def get(self, project_id: UUID) -> Project | None: ...

    def list(self) -> list[Project]: ...

    def update(self, project: Project) -> Project: ...

    def deactivate(self, project_id: UUID) -> Project | None: ...

    def name_exists(self, name: str) -> bool: ...

    def url_exists(
        self,
        *,
        application_id: UUID,
        url: str,
        environment: UrlEnvironment,
    ) -> bool: ...
