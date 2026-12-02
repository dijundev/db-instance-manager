"""凭据生成与轮换。

两条不可动摇的规则：
1. 明文只在内存里存在一瞬间，落库前就加密；
2. 同一实例同一批次只轮换一次——Celery 会重投任务，幂等靠 rotate_batch 兜。
"""

from __future__ import annotations

import logging
import secrets
import string
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.assets.models import DBInstance, InstanceCredential
from apps.common.crypto import encrypt

logger = logging.getLogger("apps.assets.credential")

# 去掉易混淆字符（0/O、1/l/I）留给运维手抄的场景
PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*-_=+"

DEFAULT_USERNAMES = {
    "mysql": "root",
    "postgresql": "postgres",
    "redis": "default",
    "mongodb": "admin",
}


def generate_password(length: int | None = None) -> str:
    """用 secrets 而非 random：random 是可预测的伪随机，不能用于凭据。"""
    length = length or settings.CREDENTIAL_PASSWORD_LENGTH
    if length < 12:
        raise ValueError("密码长度不得小于 12")
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))


def default_username(instance: DBInstance) -> str:
    return DEFAULT_USERNAMES.get(instance.cluster.engine, "admin")


def current_batch(now=None) -> str:
    """把时间切成 N 小时一段，返回段编号。

    同一段内多次调用结果一致，因此可作为「本批次已轮换」的判定依据。
    """
    now = now or timezone.now()
    hours = int(getattr(settings, "CREDENTIAL_ROTATE_INTERVAL_HOURS", 12)) or 12
    return str(int(now.timestamp() // 3600) // hours)


def rotate_instance_credential(
    instance: DBInstance,
    *,
    batch: str | None = None,
    username: str | None = None,
    password: str | None = None,
    force: bool = False,
) -> InstanceCredential | None:
    """轮换单个实例的凭据。

    返回新凭据；本批次已轮换过则返回 None（幂等跳过）。
    force=True 用于人工触发，跳过批次判定。
    """
    if force:
        batch = f"manual-{uuid4().hex[:16]}"
    else:
        batch = batch or current_batch()

    with transaction.atomic():
        locked = DBInstance.objects.select_for_update().filter(pk=instance.pk).first()
        if locked is None:
            logger.warning("实例 %s 不存在，跳过轮换", instance.pk)
            return None

        if InstanceCredential.objects.filter(instance=locked, rotate_batch=batch).exists():
            return None

        latest = locked.credentials.order_by("-version").first()
        next_version = (latest.version if latest else 0) + 1
        plaintext = password or generate_password()

        # 先把旧版本置为失效，再插入新版本：任何时刻生效版本至多一条
        locked.credentials.filter(is_active=True).update(is_active=False)

        credential = InstanceCredential.objects.create(
            instance=locked,
            username=username or (latest.username if latest else default_username(locked)),
            password_cipher=encrypt(plaintext),
            version=next_version,
            is_active=True,
            rotate_batch=batch,
            rotated_at=timezone.now(),
        )
    return credential


def ensure_initial_credential(instance: DBInstance, *, username: str | None = None) -> InstanceCredential:
    """实例创建时补一条 v1 凭据，避免出现"有实例没密码"的空档。"""
    existing = instance.credentials.filter(version=1).first()
    if existing:
        return existing
    return InstanceCredential.objects.create(
        instance=instance,
        username=username or default_username(instance),
        password_cipher=encrypt(generate_password()),
        version=1,
        is_active=True,
        rotate_batch="",
        rotated_at=timezone.now(),
    )


def rotate_all_credentials(batch: str | None = None) -> dict:
    """全量轮换。单条失败不中断整体，返回汇总供日志和观测。"""
    batch = batch or current_batch()
    stats = {"batch": batch, "rotated": 0, "skipped": 0, "failed": 0}

    queryset = DBInstance.objects.filter(is_active=True).select_related("cluster")
    for instance in queryset.iterator(chunk_size=200):
        try:
            credential = rotate_instance_credential(instance, batch=batch)
        except Exception:
            logger.exception("实例 %s(%s) 凭据轮换失败", instance.pk, instance.name)
            stats["failed"] += 1
            continue

        if credential is None:
            stats["skipped"] += 1
        else:
            stats["rotated"] += 1

    return stats
