from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from a11ypulse.application.projects.ports import ProjectRepository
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
from a11ypulse.domain.projects.rules import DomainValidationError
from a11ypulse.presentation.projects.dependencies import get_repository
from a11ypulse.presentation.projects.schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


def _to_input(payload: ProjectCreate) -> ProjectInput:
    return ProjectInput(
        name=payload.name,
        description=payload.description,
        applications=tuple(
            ApplicationInput(
                name=application.name,
                monitored_urls=tuple(
                    MonitoredUrlInput(item.url, item.environment)
                    for item in application.monitored_urls
                ),
            )
            for application in payload.applications
        ),
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    repository: ProjectRepository = Depends(get_repository),
) -> ProjectResponse:
    try:
        project = CreateProject(repository).execute(_to_input(payload))
    except DomainValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (ProjectNameConflictError, MonitoredUrlConflictError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return ProjectResponse.from_entity(project)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    repository: ProjectRepository = Depends(get_repository),
) -> list[ProjectResponse]:
    return [ProjectResponse.from_entity(item) for item in ListProjects(repository).execute()]


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    repository: ProjectRepository = Depends(get_repository),
) -> ProjectResponse:
    try:
        project = GetProject(repository).execute(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ProjectResponse.from_entity(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    repository: ProjectRepository = Depends(get_repository),
) -> ProjectResponse:
    try:
        project = UpdateProject(repository).execute(
            project_id,
            name=payload.name,
            description=payload.description,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectNameConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return ProjectResponse.from_entity(project)


@router.post("/{project_id}/deactivate", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_project(
    project_id: UUID,
    repository: ProjectRepository = Depends(get_repository),
) -> Response:
    try:
        DeactivateProject(repository).execute(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
