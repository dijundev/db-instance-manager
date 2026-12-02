"""业务异常与统一异常处理。

约定：所有对外错误都是 {"code": 非0, "message": "...", "data": ...}，
code 取 HTTP 状态码 × 100，业务自定义错误可覆盖。
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessError(Exception):
    """业务规则不满足。"""

    default_code = 40000
    default_status = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str = "", code: int | None = None, http_status: int | None = None):
        self.message = message or "请求无法处理"
        self.code = code if code is not None else self.default_code
        self.http_status = http_status if http_status is not None else self.default_status
        super().__init__(self.message)


class NotFoundError(BusinessError):
    default_code = 40400
    default_status = status.HTTP_404_NOT_FOUND


class ConflictError(BusinessError):
    default_code = 40900
    default_status = status.HTTP_409_CONFLICT


def _first_message(detail) -> str:
    if isinstance(detail, dict):
        for key, value in detail.items():
            message = _first_message(value)
            if message:
                return message if key in {"non_field_errors", "detail"} else f"{key}: {message}"
        return ""
    if isinstance(detail, (list, tuple)):
        for item in detail:
            message = _first_message(item)
            if message:
                return message
        return ""
    return str(detail)


def _wrap(code: int, message: str, http_status: int, data=None) -> Response:
    response = Response({"code": code, "message": message, "data": data}, status=http_status)
    # 标记已包装，视图层的 finalize_response 不再二次包装
    response._wrapped = True
    return response


def api_exception_handler(exc, context) -> Response | None:
    if isinstance(exc, BusinessError):
        return _wrap(exc.code, exc.message, exc.http_status)

    if isinstance(exc, ValidationError):
        return _wrap(
            40000,
            _first_message(exc.detail) or "参数校验未通过",
            status.HTTP_400_BAD_REQUEST,
            exc.detail,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        # 非 DRF 异常交给 Django 处理（DEBUG 下看 traceback，生产返回 500）
        return None

    detail = response.data
    message = _first_message(detail) or "请求失败"
    return _wrap(response.status_code * 100, message, response.status_code, detail)


__all__ = [
    "BusinessError",
    "NotFoundError",
    "ConflictError",
    "APIException",
    "api_exception_handler",
]
