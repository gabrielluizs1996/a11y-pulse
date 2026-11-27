from __future__ import annotations

from celery import Celery

from a11ypulse.domain.scans.entities import ScanJob

SCAN_TASK_NAME = "a11ypulse.scans.run"
_PAYLOAD_KEY = "payload"


class CeleryScanJobDispatcher:
    """Publica o payload versionado do Scan na fila do Celery."""

    def __init__(self, app: Celery) -> None:
        self._app = app

    def dispatch(self, job: ScanJob) -> None:
        self._app.send_task(SCAN_TASK_NAME, kwargs={_PAYLOAD_KEY: job.to_dict()})
