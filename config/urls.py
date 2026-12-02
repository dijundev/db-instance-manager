"""URL 汇总。

业务接口统一挂在 /api/v1/ 下，由 DefaultRouter 生成路由。
"""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.assets.views import ClusterViewSet, DBInstanceViewSet
from apps.organization.views import DepartmentViewSet
from apps.statistics.views import DailyStatsViewSet

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("clusters", ClusterViewSet, basename="cluster")
router.register("instances", DBInstanceViewSet, basename="instance")
router.register("statistics/daily", DailyStatsViewSet, basename="daily-stats")


def healthz(request):
    """存活探针，不查库，避免数据库抖动导致被误判下线。"""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(router.urls)),
    path("api-auth/", include("rest_framework.urls")),
    path("healthz", healthz),
]
