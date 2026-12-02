"""数据库资产模型：集群 / 实例 / 凭据 / 探测记录。

关系：Department 1—N Cluster 1—N DBInstance 1—N InstanceCredential
                                            └—N ProbeRecord
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.organization.models import Department


class Cluster(models.Model):
    ENGINE_MYSQL = "mysql"
    ENGINE_POSTGRESQL = "postgresql"
    ENGINE_REDIS = "redis"
    ENGINE_MONGODB = "mongodb"
    ENGINE_CHOICES = [
        (ENGINE_MYSQL, "MySQL"),
        (ENGINE_POSTGRESQL, "PostgreSQL"),
        (ENGINE_REDIS, "Redis"),
        (ENGINE_MONGODB, "MongoDB"),
    ]

    ENV_DEV = "dev"
    ENV_TEST = "test"
    ENV_PROD = "prod"
    ENV_CHOICES = [(ENV_DEV, "开发"), (ENV_TEST, "测试"), (ENV_PROD, "生产")]

    name = models.CharField(max_length=64, verbose_name="集群名称")
    code = models.CharField(max_length=64, unique=True, verbose_name="集群编码")
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="clusters",
        verbose_name="归属部门",
    )
    engine = models.CharField(max_length=16, choices=ENGINE_CHOICES, verbose_name="数据库引擎")
    env = models.CharField(max_length=8, choices=ENV_CHOICES, default=ENV_DEV, verbose_name="环境")
    description = models.TextField(blank=True, default="", verbose_name="说明")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        ordering = ["code"]
        verbose_name = "集群"
        verbose_name_plural = "集群"
        constraints = [
            models.UniqueConstraint(fields=["department", "name"], name="uniq_cluster_department_name"),
        ]
        indexes = [
            models.Index(fields=["department", "is_active"], name="idx_cluster_dept_active"),
        ]

    def __str__(self) -> str:
        return f"{self.name}({self.code})"


class DBInstance(models.Model):
    ROLE_PRIMARY = "primary"
    ROLE_REPLICA = "replica"
    ROLE_CHOICES = [(ROLE_PRIMARY, "主库"), (ROLE_REPLICA, "从库")]

    STATUS_UNKNOWN = "unknown"
    STATUS_ONLINE = "online"
    STATUS_OFFLINE = "offline"
    STATUS_CHOICES = [
        (STATUS_UNKNOWN, "未知"),
        (STATUS_ONLINE, "可达"),
        (STATUS_OFFLINE, "不可达"),
    ]

    name = models.CharField(max_length=64, verbose_name="实例名称")
    cluster = models.ForeignKey(
        Cluster,
        on_delete=models.PROTECT,
        related_name="instances",
        verbose_name="归属集群",
    )
    host = models.CharField(max_length=128, verbose_name="主机地址")
    port = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(65535)],
        verbose_name="端口",
    )
    role = models.CharField(max_length=8, choices=ROLE_CHOICES, default=ROLE_PRIMARY, verbose_name="角色")
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_UNKNOWN,
        db_index=True,
        verbose_name="最近探测状态",
    )
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    tags = models.JSONField(default=dict, blank=True, verbose_name="标签")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        ordering = ["cluster__code", "name"]
        verbose_name = "数据库实例"
        verbose_name_plural = "数据库实例"
        constraints = [
            # 同一主机端口不能重复登记，避免台账里出现两条指向同一个库
            models.UniqueConstraint(fields=["host", "port"], name="uniq_instance_host_port"),
        ]
        indexes = [
            models.Index(fields=["cluster", "is_active"], name="idx_instance_cluster_active"),
        ]

    def __str__(self) -> str:
        return f"{self.name}@{self.host}:{self.port}"

    @property
    def endpoint(self) -> str:
        return f"{self.host}:{self.port}"


class InstanceCredential(models.Model):
    """实例凭据。

    password_cipher 存 Fernet 密文，明文不落库、不进日志。
    每次轮换新增一条 version 记录、旧的置为失效，保证可追溯。
    """

    instance = models.ForeignKey(
        DBInstance,
        on_delete=models.CASCADE,
        related_name="credentials",
        verbose_name="所属实例",
    )
    username = models.CharField(max_length=64, verbose_name="账号")
    password_cipher = models.TextField(verbose_name="密码密文")
    version = models.PositiveIntegerField(default=1, verbose_name="版本号")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否当前生效")
    rotate_batch = models.CharField(
        max_length=32,
        blank=True,
        default="",
        db_index=True,
        verbose_name="轮换批次",
    )
    rotated_at = models.DateTimeField(default=timezone.now, verbose_name="生效时间")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        ordering = ["-version"]
        verbose_name = "实例凭据"
        verbose_name_plural = "实例凭据"
        constraints = [
            models.UniqueConstraint(fields=["instance", "version"], name="uniq_credential_instance_version"),
        ]
        indexes = [
            models.Index(fields=["instance", "is_active"], name="idx_credential_instance_active"),
        ]

    def __str__(self) -> str:
        return f"{self.instance_id}-v{self.version}"

    def reveal_password(self) -> str:
        """解密出明文。只在显式要求查看时调用。"""
        from apps.common.crypto import decrypt

        return decrypt(self.password_cipher)


class ProbeRecord(models.Model):
    ERROR_NONE = ""
    ERROR_TIMEOUT = "timeout"
    ERROR_REFUSED = "refused"
    ERROR_DNS = "dns"
    ERROR_OTHER = "other"
    ERROR_CHOICES = [
        (ERROR_NONE, "无"),
        (ERROR_TIMEOUT, "超时"),
        (ERROR_REFUSED, "连接被拒"),
        (ERROR_DNS, "域名解析失败"),
        (ERROR_OTHER, "其他"),
    ]

    instance = models.ForeignKey(
        DBInstance,
        on_delete=models.CASCADE,
        related_name="probe_records",
        verbose_name="实例",
    )
    reachable = models.BooleanField(verbose_name="是否可达")
    latency_ms = models.FloatField(null=True, blank=True, verbose_name="建连耗时(ms)")
    error = models.CharField(
        max_length=16,
        choices=ERROR_CHOICES,
        blank=True,
        default=ERROR_NONE,
        verbose_name="失败原因",
    )
    probed_at = models.DateTimeField(default=timezone.now, db_index=True, verbose_name="探测时间")

    class Meta:
        ordering = ["-probed_at"]
        verbose_name = "探测记录"
        verbose_name_plural = "探测记录"
        indexes = [
            models.Index(fields=["instance", "-probed_at"], name="idx_probe_instance_time"),
        ]

    def __str__(self) -> str:
        return f"{self.instance_id} {'ok' if self.reachable else 'fail'}"
