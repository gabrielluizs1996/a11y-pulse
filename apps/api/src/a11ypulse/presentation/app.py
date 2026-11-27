from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from starlette.types import ASGIApp

from a11ypulse.config.settings import Settings
from a11ypulse.domain.correlation import normalize_correlation_id
from a11ypulse.infrastructure.celery_app import create_celery_app
from a11ypulse.infrastructure.database import create_db_engine, create_session_factory
from a11ypulse.infrastructure.logging import configure_logging
from a11ypulse.infrastructure.telemetry import setup_telemetry
from a11ypulse.presentation.health import DependencyStatus, collect_health
from a11ypulse.presentation.projects.router import router as projects_router
from a11ypulse.presentation.scans.router import router as scans_router


def normalize_request_id(value: str | None) -> str:
    """Normaliza o `X-Request-ID` com a mesma regra de correlação do domínio."""

    return normalize_correlation_id(value)


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, service_name: str) -> None:
        super().__init__(app)
        self._service_name = service_name

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = normalize_request_id(request.headers.get("x-request-id"))
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            service=self._service_name,
        )
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        response.headers["X-Request-ID"] = request_id
        return response


def create_app(settings: Settings) -> FastAPI:
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="A11yPulse API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.celery_app = create_celery_app(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["X-Request-ID", "Content-Type"],
    )
    app.add_middleware(CorrelationIdMiddleware, service_name=settings.service_name)
    setup_telemetry(app, settings)
    app.include_router(projects_router)
    app.include_router(scans_router)

    @app.get("/health")
    def health(request: Request) -> JSONResponse:
        report = collect_health(
            engine=request.app.state.engine,
            redis_url=settings.redis_url,
            service_name=settings.service_name,
        )
        status_code = 200 if report.status is DependencyStatus.OK else 503
        return JSONResponse(status_code=status_code, content=report.model_dump(mode="json"))

    return app
