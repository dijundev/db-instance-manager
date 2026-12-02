"""每日统计结果。

不实时算：每天 00:00 落一次快照，查询走这张结果表。
好处是历史可回看——「上个月这个部门有多少实例」不能靠实时算出来。
"""

from django.db import models

from apps.assets.models import Cluster
from apps.organization.models import Department


class InstanceStatsDaily(models.Model):
    stat_date = models.DateField(db_index=True, verbose_name="统计日期")
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="daily_stats",
        verbose_name="部门",
    )
    cluster = models.ForeignKey(
        Cluster,
        on_delete=models.PROTECT,
        related_name="daily_stats",
        verbose_name="集群",
    )
    instance_count = models.PositiveIntegerField(default=0, verbose_name="实例总数")
    online_count = models.PositiveIntegerField(default=0, verbose_name="可达实例数")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        ordering = ["-stat_date", "department__code", "cluster__code"]
        verbose_name = "每日实例统计"
        verbose_name_plural = "每日实例统计"
        constraints = [
            # 唯一键是幂等的落点：任务重跑只会更新，不会插重复行
            models.UniqueConstraint(
                fields=["stat_date", "department", "cluster"],
                name="uniq_stats_date_dept_cluster",
            ),
        ]
        indexes = [
            models.Index(fields=["stat_date", "department"], name="idx_stats_date_dept"),
        ]

    def __str__(self) -> str:
        return f"{self.stat_date} {self.department_id}/{self.cluster_id}: {self.instance_count}"

    @property
    def online_rate(self) -> float:
        if not self.instance_count:
            return 0.0
        return round(self.online_count / self.instance_count, 4)
