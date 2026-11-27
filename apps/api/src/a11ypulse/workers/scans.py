from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from functools import lru_cache
from typing import NoReturn

import structlog
from celery import Task
from sqlalchemy import Engine

from a11ypulse.application.scans.use_cases import (
    FailScan,
    RunScan,
    RunScanInput,
    ScanApplicationError,
    ScanExecutionError,
)
from a11ypulse.config.settings import get_settings
from a11ypulse.domain.scans.entities import ScanJob
from a11ypulse.domain.scans.rules import ScanPayloadError
from a11ypulse.infrastructure.database import create_db_engine, create_session_factory
from a11ypulse.infrastructure.scans.executor import NoOpScanExecutor
from a11ypulse.infrastructure.scans.repository import SqlAlchemyScanRepository

RetryCallback = Callable[[BaseException, int], NoReturn]
logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def _engine() -> Engine:
    return create_db_engine(get_settings().database_url)


@contextmanager
def scan_use_cases() -> Iterator[tuple[RunScan, FailScan]]:
    """Composição da tarefa: abre, confirma ou desfaz a sessão."""

    factory = create_session_factory(_engine())
    with factory() as session:
        repository = SqlAlchemyScanRepository(session)
        try:
            yield RunScan(repository, NoOpScanExecutor()), FailScan(repository)
        except Exception:
            session.rollback()
            raise
        else:
            session.commit()


def _failure_result(job: ScanJob, reason: str) -> dict[str, object]:
    return {
        "scan_id": str(job.scan_id),
        "job_id": str(job.job_id),
        "correlation_id": job.correlation_id,
        "status": "failed",
        "failure_reason": reason,
    }


def process_scan_job(
    payload: Mapping[str, object],
    *,
    run_scan: RunScan,
    fail_scan: FailScan,
    retry: RetryCallback,
    attempt: int,
    max_retries: int,
    service_name: str,
) -> dict[str, object]:
    """Núcleo testável da tarefa: sem Celery, Redis ou banco reais."""

    try:
        job = ScanJob.from_dict(payload)
    except ScanPayloadError as exc:
        logger.error("scan_payload_invalid", reason=str(exc))
        raise

    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        correlation_id=job.correlation_id,
        job_id=str(job.job_id),
        scan_id=str(job.scan_id),
        service=service_name,
    )
    started = time.monotonic()
    try:
        result = run_scan.execute(
            RunScanInput(
                job_id=job.job_id,
                scan_id=job.scan_id,
                correlation_id=job.correlation_id,
            )
        )
    except ScanExecutionError as exc:
        duration_ms = round((time.monotonic() - started) * 1000)
        logger.warning(
            "scan_execution_failed",
            attempt=attempt,
            duration_ms=duration_ms,
            failure_reason=str(exc),
        )
        if attempt >= max_retries:
            fail_scan.execute(job.scan_id, reason=str(exc))
            logger.error(
                "scan_failed",
                attempt=attempt,
                duration_ms=duration_ms,
                failure_reason=str(exc),
            )
            return _failure_result(job, str(exc))
        retry(exc, attempt)
    except ScanApplicationError as exc:
        duration_ms = round((time.monotonic() - started) * 1000)
        logger.error(
            "scan_failed",
            attempt=attempt,
            duration_ms=duration_ms,
            failure_reason=str(exc),
        )
        fail_scan.execute(job.scan_id, reason=str(exc))
        return _failure_result(job, str(exc))
    else:
        logger.info(
            "scan_completed",
            duration_ms=round((time.monotonic() - started) * 1000),
            checks_executed=result.checks_executed,
        )
        return {
            "scan_id": str(job.scan_id),
            "job_id": str(job.job_id),
            "correlation_id": job.correlation_id,
            "status": "completed",
            "checks_executed": result.checks_executed,
        }
    finally:
        structlog.contextvars.clear_contextvars()


def run_scan_task(self: Task, payload: dict[str, object]) -> dict[str, object]:
    """Tarefa Celery fina: apenas compõe dependências e delega."""

    settings = get_settings()

    def retry(exc: BaseException, attempt: int) -> NoReturn:
        countdown = min(
            settings.scan_retry_backoff_seconds * (2**attempt),
            settings.scan_retry_backoff_max_seconds,
        )
        raise self.retry(exc=exc, countdown=countdown)

    with scan_use_cases() as (run_scan, fail_scan):
        return process_scan_job(
            payload,
            run_scan=run_scan,
            fail_scan=fail_scan,
            retry=retry,
            attempt=self.request.retries,
            max_retries=settings.scan_max_retries,
            service_name=settings.service_name,
        )
