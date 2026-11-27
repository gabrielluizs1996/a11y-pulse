from fastapi import Depends, Request
from sqlalchemy.orm import Session

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.application.scans.ports import ScanJobDispatcher, ScanRepository
from a11ypulse.infrastructure.projects.repository import SqlAlchemyProjectRepository
from a11ypulse.infrastructure.scans.dispatcher import CeleryScanJobDispatcher
from a11ypulse.infrastructure.scans.repository import SqlAlchemyScanRepository
from a11ypulse.presentation.projects.dependencies import get_session


def get_projects(session: Session = Depends(get_session)) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)


def get_scans(session: Session = Depends(get_session)) -> ScanRepository:
    return SqlAlchemyScanRepository(session)


def get_dispatcher(request: Request) -> ScanJobDispatcher:
    return CeleryScanJobDispatcher(request.app.state.celery_app)
