"""Celery application (owner: M1). Start a worker with:
    celery -A app.worker worker --loglevel=info --concurrency=2
"""
from celery import Celery

from .core.config import settings

celery_app = Celery("sentinelle", broker=settings.broker_url, backend=settings.broker_url,
                    include=["app.pipeline", "app.agents", "app.scheduling", "app.documents"])
celery_app.conf.update(
    task_always_eager=settings.celery_eager,
    task_acks_late=True,                 # a crashed worker does not lose the task
    worker_prefetch_multiplier=1,
    task_soft_time_limit=900,            # 15 min per stage
    task_time_limit=960,
    broker_connection_retry_on_startup=True,
    beat_schedule={"schedules": {"task": "schedules.tick", "schedule": 60.0, "options": {"expires": 55}},
                   "retention": {"task": "documents.purge", "schedule": 3600.0}},
)
