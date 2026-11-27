from collections.abc import Callable
from enum import StrEnum

import structlog
from pydantic import BaseModel
from sqlalchemy.engine import Engine

from a11ypulse.infrastructure.database import check_postgres
from a11ypulse.infrastructure.redis import check_redis

logger = structlog.get_logger()


class DependencyStatus(StrEnum):
    OK = "ok"
    ERROR = "error"


class HealthResponse(BaseModel):
    status: DependencyStatus
    service: str
    checks: dict[str, DependencyStatus]


def _probe(name: str, check: Callable[[], None]) -> DependencyStatus:
    try:
        check()
    except Exception:
        logger.warning("health_check_failed", dependency=name, exc_info=True)
        return DependencyStatus.ERROR
    return DependencyStatus.OK


def collect_health(*, engine: Engine, redis_url: str, service_name: str) -> HealthResponse:
    checks = {
        "postgres": _probe("postgres", lambda: check_postgres(engine)),
        "redis": _probe("redis", lambda: check_redis(redis_url)),
    }
    status = (
        DependencyStatus.OK
        if all(item is DependencyStatus.OK for item in checks.values())
        else DependencyStatus.ERROR
    )
    return HealthResponse(status=status, service=service_name, checks=checks)
