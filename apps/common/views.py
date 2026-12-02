"""视图基类：把 DRF 的裸 data 统一包成 {"code", "message", "data"}。

放在基类而不是逐个视图里手写，避免新增接口时漏掉包装。
"""

from rest_framework import viewsets


class ApiResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if getattr(response, "_wrapped", False):
            return response
        # 204 无 body，不包装
        if getattr(response, "data", None) is None:
            return response
        response.data = {"code": 0, "message": "ok", "data": response.data}
        response._wrapped = True
        return response


class ApiModelViewSet(ApiResponseMixin, viewsets.ModelViewSet):
    """完整增删改查。"""


class ApiReadOnlyModelViewSet(ApiResponseMixin, viewsets.ReadOnlyModelViewSet):
    """只读列表与详情。"""
