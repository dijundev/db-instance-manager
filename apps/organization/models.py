"""部门模型。"""

from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=64, unique=True, verbose_name="部门名称")
    code = models.CharField(max_length=32, unique=True, db_index=True, verbose_name="部门编码")
    owner = models.CharField(max_length=64, blank=True, default="", verbose_name="负责人")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        ordering = ["code"]
        verbose_name = "部门"
        verbose_name_plural = "部门"

    def __str__(self) -> str:
        return f"{self.name}({self.code})"
