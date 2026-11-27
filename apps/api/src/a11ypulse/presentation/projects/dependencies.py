from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from a11ypulse.application.projects.ports import ProjectRepository
from a11ypulse.infrastructure.projects.repository import SqlAlchemyProjectRepository


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        else:
            session.commit()


def get_repository(session: Session = Depends(get_session)) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)
