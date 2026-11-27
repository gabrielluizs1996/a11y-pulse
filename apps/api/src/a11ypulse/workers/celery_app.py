from a11ypulse.config.settings import get_settings
from a11ypulse.infrastructure.celery_app import create_celery_app
from a11ypulse.infrastructure.logging import configure_logging
from a11ypulse.infrastructure.scans.dispatcher import SCAN_TASK_NAME
from a11ypulse.workers.scans import run_scan_task

settings = get_settings()
configure_logging(settings)
celery_app = create_celery_app(settings)


def ping() -> str:
    """Confirma que o processo worker carregou a aplicação. Não é tarefa de produto."""

    return "pong"


ping_task = celery_app.task(name="a11ypulse.ping")(ping)
# `bind=True` é obrigatório: a tarefa usa `self.retry` e `self.request.retries`.
scan_task = celery_app.task(name=SCAN_TASK_NAME, bind=True)(run_scan_task)
