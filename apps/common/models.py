"""公共模型：仅请求耗时记录，服务于中间件。"""

from django.db import models


class RequestMetric(models.Model):
    path = models.CharField(max_length=255)
    method = models.CharField(max_length=8)
    status_code = models.PositiveSmallIntegerField()
    duration_ms = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "请求耗时记录"
        verbose_name_plural = "请求耗时记录"

    def __str__(self) -> str:
        return f"{self.method} {self.path} {self.status_code} {self.duration_ms}ms"
