"""Celery 实例与定时调度表。

Beat 调度集中在这里，不散落在各 app，便于一眼看到全部周期任务。
"""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("db_instance_manager")

# 以 CELERY_ 为前缀从 Django settings 读取配置
app.config_from_object("django.conf:settings", namespace="CELERY")

# 自动发现各 app 下的 tasks.py
app.autodiscover_tasks()

app.conf.beat_schedule = {
    # 每 12 小时（00:00 / 12:00）轮换一次实例密码
    "rotate-instance-credentials": {
        "task": "assets.rotate_credentials",
        "schedule": crontab(minute=0, hour="*/12"),
    },
    # 每日 00:00 汇总「部门 × 集群」实例数量
    "aggregate-daily-instance-stats": {
        "task": "statistics.aggregate_daily_stats",
        "schedule": crontab(minute=0, hour=0),
    },
    # 每天清理 90 天前的探测记录，避免 ProbeRecord 无限膨胀
    "purge-expired-probe-records": {
        "task": "assets.purge_expired_probe_records",
        "schedule": crontab(minute=30, hour=3),
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:  # pragma: no cover - 仅手动调试用
    print(f"Request: {self.request!r}")
