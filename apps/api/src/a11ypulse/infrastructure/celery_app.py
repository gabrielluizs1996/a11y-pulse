from celery import Celery

from a11ypulse.config.settings import Settings


def create_celery_app(settings: Settings) -> Celery:
    app = Celery(
        "a11ypulse",
        broker=settings.redis_url,
        backend=settings.redis_url,
    )
    app.conf.update(
        task_default_queue="a11ypulse",
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        task_max_retries=settings.scan_max_retries,
        task_time_limit=settings.scan_job_time_limit_seconds,
        task_soft_time_limit=settings.scan_job_soft_time_limit_seconds,
        result_expires=settings.scan_result_expires_seconds,
    )
    return app
