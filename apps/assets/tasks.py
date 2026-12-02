import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from apps.assets.models import ProbeRecord
from apps.assets.services.credential import rotate_all_credentials

logger = logging.getLogger("apps.assets.tasks")


@shared_task(name="assets.rotate_credentials")
def rotate_credentials(batch: str | None = None) -> dict:
    """每 12 小时轮换全部有效实例的密码。

    幂等由 rotate_batch 保证：同一批次重复执行只会 skipped。
    """
    stats = rotate_all_credentials(batch=batch)
    logger.info("凭据轮换完成：%s", stats)
    return stats


@shared_task(name="assets.purge_expired_probe_records")
def purge_expired_probe_records(retention_days: int | None = None) -> dict:
    """清理过期探测记录，避免表无限增长。"""
    days = retention_days or settings.PROBE_RECORD_RETENTION_DAYS
    cutoff = timezone.now() - timedelta(days=days)
    deleted, _details = ProbeRecord.objects.filter(probed_at__lt=cutoff).delete()
    logger.info("清理 %s 天前的探测记录 %s 条", days, deleted)
    return {"deleted": deleted, "cutoff": cutoff.isoformat()}
