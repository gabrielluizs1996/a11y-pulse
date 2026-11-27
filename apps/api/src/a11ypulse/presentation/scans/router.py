from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi import status as http_status
from fastapi.responses import JSONResponse

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.application.scans.ports import ScanJobDispatcher, ScanRepository
from a11ypulse.application.scans.use_cases import (
    GetScan,
    ListScans,
    MonitoredUrlNotFoundError,
    ProjectNotFoundError,
    RequestScan,
    RequestScanInput,
    ScanNotFoundError,
    ScanValidationError,
)
from a11ypulse.domain.projects.rules import DomainValidationError
from a11ypulse.domain.scans.rules import ScanPayloadError
from a11ypulse.domain.scans.value_objects import ScanStatus
from a11ypulse.presentation.scans.dependencies import (
    get_dispatcher,
    get_projects,
    get_scans,
)
from a11ypulse.presentation.scans.schemas import ScanCreate, ScanResponse

router = APIRouter(prefix="/api/v1/scans", tags=["scans"])


@router.post(
    "",
    response_model=ScanResponse,
    status_code=http_status.HTTP_201_CREATED,
    responses={
        http_status.HTTP_200_OK: {
            "model": ScanResponse,
            "description": "Reenvio idempotente do mesmo job",
        },
    },
)
def request_scan(
    payload: ScanCreate,
    request: Request,
    projects: ProjectRepository = Depends(get_projects),
    scans: ScanRepository = Depends(get_scans),
    dispatcher: ScanJobDispatcher = Depends(get_dispatcher),
) -> Response:
    try:
        result = RequestScan(projects, scans, dispatcher).execute(
            RequestScanInput(
                project_id=payload.project_id,
                monitored_url_id=payload.monitored_url_id,
                correlation_id=getattr(request.state, "request_id", None),
                idempotency_key=payload.idempotency_key,
            )
        )
    except (ProjectNotFoundError, MonitoredUrlNotFoundError) as exc:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (DomainValidationError, ScanPayloadError, ScanValidationError) as exc:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    body = ScanResponse.from_entity(result.scan).model_dump(mode="json")
    code = http_status.HTTP_200_OK if not result.created else http_status.HTTP_201_CREATED
    return JSONResponse(status_code=code, content=body)


@router.get("", response_model=list[ScanResponse])
def list_scans(
    project_id: UUID | None = None,
    status: ScanStatus | None = None,
    scans: ScanRepository = Depends(get_scans),
) -> list[ScanResponse]:
    return [
        ScanResponse.from_entity(item)
        for item in ListScans(scans).execute(project_id=project_id, status=status)
    ]


@router.get("/{scan_id}", response_model=ScanResponse)
def get_scan(
    scan_id: UUID,
    scans: ScanRepository = Depends(get_scans),
) -> ScanResponse:
    try:
        scan = GetScan(scans).execute(scan_id)
    except ScanNotFoundError as exc:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ScanResponse.from_entity(scan)
