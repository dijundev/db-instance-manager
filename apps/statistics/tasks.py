import logging
from datetime import date

from celery import shared_task

from apps.statistics.services import aggregate_daily_stats as _aggregate_daily_stats

logger = logging.getLogger("apps.statistics.tasks")


@shared_task(name="statistics.aggregate_daily_stats")
def aggregate_daily_stats(stat_date: str | None = None) -> dict:
    """每日 00:00 汇总「部门 × 集群」实例数量并入库。

    stat_date 传 ISO 日期字符串可补跑历史某天。
    """
    target = date.fromisoformat(stat_date) if stat_date else None
    written = _aggregate_daily_stats(target)
    result = {"stat_date": (target or "").isoformat() if target else "today", "rows": written}
    logger.info("每日统计完成：%s", result)
    return result
