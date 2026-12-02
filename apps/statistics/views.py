from apps.common.views import ApiReadOnlyModelViewSet
from apps.statistics.models import InstanceStatsDaily
from apps.statistics.serializers import InstanceStatsDailySerializer


class DailyStatsViewSet(ApiReadOnlyModelViewSet):
    """统计结果只读。数据由定时任务写入，不接受接口改。"""

    serializer_class = InstanceStatsDailySerializer

    def get_queryset(self):
        queryset = InstanceStatsDaily.objects.select_related("department", "cluster")
        params = self.request.query_params
        if value := params.get("stat_date"):
            queryset = queryset.filter(stat_date=value)
        if value := params.get("department"):
            queryset = queryset.filter(department_id=value)
        if value := params.get("cluster"):
            queryset = queryset.filter(cluster_id=value)
        return queryset.order_by("-stat_date", "department__code", "cluster__code")
