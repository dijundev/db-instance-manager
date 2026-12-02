"""请求耗时中间件。

- 响应头回写 X-Request-Duration-Ms，方便前端和网关直接看
- 超阈值打 warning，便于按日志捞慢请求
- 落 RequestMetric 表，供后续按接口聚合（可用 REQUEST_TIMING_PERSIST 关掉）
"""

from __future__ import annotations

import logging
import time

from django.conf import settings

logger = logging.getLogger("apps.common.request")

# 静态资源与 admin 内置脚本不统计，避免噪声
EXCLUDED_PREFIXES = ("/static/", "/admin/jsi18n/", "/favicon.ico")


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        try:
            response = self.get_response(request)
        except Exception:
            # 异常路径同样要记录，否则最需要看的请求反而没数据
            duration_ms = self._elapsed(started)
            self._report(request, 500, duration_ms)
            self._persist(request, 500, duration_ms)
            raise

        duration_ms = self._elapsed(started)
        status_code = getattr(response, "status_code", 0)
        response["X-Request-Duration-Ms"] = str(duration_ms)
        self._report(request, status_code, duration_ms)
        self._persist(request, status_code, duration_ms)
        return response

    @staticmethod
    def _elapsed(started: float) -> float:
        return round((time.perf_counter() - started) * 1000, 2)

    @staticmethod
    def _should_skip(path: str) -> bool:
        return path.startswith(EXCLUDED_PREFIXES)

    @staticmethod
    def _report(request, status_code: int, duration_ms: float) -> None:
        slow_threshold = getattr(settings, "SLOW_REQUEST_MS", 500)
        if duration_ms >= slow_threshold:
            logger.warning(
                "slow request %s %s -> %s in %.2f ms",
                request.method,
                request.path,
                status_code,
                duration_ms,
            )
        else:
            logger.info(
                "%s %s -> %s in %.2f ms",
                request.method,
                request.path,
                status_code,
                duration_ms,
            )

    @staticmethod
    def _persist(request, status_code: int, duration_ms: float) -> None:
        if not getattr(settings, "REQUEST_TIMING_PERSIST", True):
            return
        if RequestTimingMiddleware._should_skip(request.path):
            return
        try:
            from apps.common.models import RequestMetric

            RequestMetric.objects.create(
                path=request.path[:255],
                method=(request.method or "")[:8],
                status_code=status_code,
                duration_ms=duration_ms,
            )
        except Exception:
            # 统计失败绝不能影响主请求
            logger.exception("写入请求耗时记录失败，忽略")
