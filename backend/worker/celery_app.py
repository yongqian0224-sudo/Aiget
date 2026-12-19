"""Celery 配置与定时任务。启动：celery -A worker.celery_app worker -B"""
from celery import Celery

from app.config import settings

celery = Celery("aiget", broker=settings.redis_url, backend=settings.redis_url, include=["worker.tasks"])
celery.conf.update(
    timezone="Asia/Shanghai",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=1800,
    beat_schedule={
        "collect": {"task": "worker.tasks.run_cycle_all", "schedule": 20 * 60},      # 每 20 分钟采集一轮
        "reach": {"task": "worker.tasks.auto_reach_all", "schedule": 3 * 60},        # 每 3 分钟检查要不要发私信
        "replies": {"task": "worker.tasks.check_replies_all", "schedule": 15 * 60},  # 每 15 分钟看回复
        "health": {"task": "worker.tasks.health_check", "schedule": 30 * 60},       # 每 30 分钟健康检查
    },
)
