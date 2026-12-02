"""每日统计入库。

一次 GROUP BY 拿到「部门 × 集群」的实例数与可达数，再逐行 upsert。
刻意不逐集群查一次——集群多了那就是 N 次查询。
"""

from __future__ import annotations

from datetime import date

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.assets.models import DBInstance
from apps.statistics.models import InstanceStatsDaily


def aggregate_daily_stats(stat_date: date | None = None) -> int:
    """统计指定日期（默认今天）的实例分布，返回写入行数。

    幂等：唯一键 (stat_date, department, cluster) 命中则更新，不新增。
    """
    target = stat_date or timezone.localdate()

    rows = (
        DBInstance.objects.filter(is_active=True, cluster__is_active=True)
        .values("cluster__department_id", "cluster_id")
        .annotate(
            instance_count=Count("id"),
            online_count=Count("id", filter=Q(status=DBInstance.STATUS_ONLINE)),
        )
        .order_by("cluster__department_id", "cluster_id")
    )

    written = 0
    with transaction.atomic():
        for row in rows:
            InstanceStatsDaily.objects.update_or_create(
                stat_date=target,
                department_id=row["cluster__department_id"],
                cluster_id=row["cluster_id"],
                defaults={
                    "instance_count": row["instance_count"],
                    "online_count": row["online_count"],
                },
            )
            written += 1

    return written
