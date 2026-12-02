from django.db.models import Count, Q

from apps.common.views import ApiModelViewSet
from apps.organization.models import Department
from apps.organization.serializers import DepartmentSerializer
from apps.organization.services import deactivate_department


class DepartmentViewSet(ApiModelViewSet):
    serializer_class = DepartmentSerializer

    def get_queryset(self):
        queryset = Department.objects.annotate(
            active_cluster_count=Count("clusters", filter=Q(clusters__is_active=True))
        )
        params = self.request.query_params
        if params.get("include_inactive") != "1":
            queryset = queryset.filter(is_active=True)
        if keyword := params.get("search"):
            queryset = queryset.filter(Q(name__icontains=keyword) | Q(code__icontains=keyword))
        return queryset.order_by("code")

    def perform_destroy(self, instance):
        # 资产台账不做物理删除，只停用
        deactivate_department(instance)
