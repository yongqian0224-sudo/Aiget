"""后端只负责把任务丢进队列，真正干活的是 worker（见 worker/tasks.py）。"""
from celery import Celery

from .config import settings

celery = Celery("aiget", broker=settings.redis_url, backend=settings.redis_url)


def enqueue(task: str, *args):
    celery.send_task(f"worker.tasks.{task}", args=list(args))
