"""TCP 可达性探测。

只建连、不发协议握手，因此对 MySQL / PG / Redis / Mongo 通用。
超时是必须的：一个不可达地址会让 worker 进程一直挂着。
"""

from __future__ import annotations

import logging
import socket
import time
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.assets.models import DBInstance, ProbeRecord

logger = logging.getLogger("apps.assets.probe")


@dataclass(frozen=True)
class ProbeOutcome:
    reachable: bool
    latency_ms: float | None
    error: str


def probe_tcp(host: str, port: int, timeout: float | None = None) -> ProbeOutcome:
    timeout = settings.PROBE_TIMEOUT_SECONDS if timeout is None else timeout
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            latency = round((time.perf_counter() - started) * 1000, 2)
            return ProbeOutcome(reachable=True, latency_ms=latency, error="")
    except (TimeoutError, socket.timeout):
        return ProbeOutcome(reachable=False, latency_ms=None, error=ProbeRecord.ERROR_TIMEOUT)
    except ConnectionRefusedError:
        return ProbeOutcome(reachable=False, latency_ms=None, error=ProbeRecord.ERROR_REFUSED)
    except socket.gaierror:
        return ProbeOutcome(reachable=False, latency_ms=None, error=ProbeRecord.ERROR_DNS)
    except OSError:
        # 其余网络层错误统一归到 other，原始异常进日志，不暴露给接口调用方
        logger.warning("探测 %s:%s 出现未分类网络错误", host, port, exc_info=True)
        return ProbeOutcome(reachable=False, latency_ms=None, error=ProbeRecord.ERROR_OTHER)


def probe_instance(instance: DBInstance, timeout: float | None = None) -> ProbeRecord:
    """探测并落记录，同时把结果回写到实例状态。"""
    outcome = probe_tcp(instance.host, instance.port, timeout=timeout)
    new_status = DBInstance.STATUS_ONLINE if outcome.reachable else DBInstance.STATUS_OFFLINE

    with transaction.atomic():
        record = ProbeRecord.objects.create(
            instance=instance,
            reachable=outcome.reachable,
            latency_ms=outcome.latency_ms,
            error=outcome.error,
            probed_at=timezone.now(),
        )
        if instance.status != new_status:
            instance.status = new_status
            instance.save(update_fields=["status", "updated_at"])
    return record
