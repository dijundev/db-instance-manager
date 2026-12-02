from django.db.models import Count, Prefetch, Q
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.assets.models import Cluster, DBInstance, InstanceCredential
from apps.assets.serializers import (
    ClusterSerializer,
    DBInstanceSerializer,
    InstanceCredentialSerializer,
    ProbeRecordSerializer,
)
from apps.assets.services.cluster import deactivate_cluster
from apps.assets.services.credential import ensure_initial_credential, rotate_instance_credential
from apps.assets.services.probe import probe_instance
from apps.common.views import ApiModelViewSet


class ClusterViewSet(ApiModelViewSet):
    serializer_class = ClusterSerializer

    def get_queryset(self):
        queryset = Cluster.objects.select_related("department").annotate(
            active_instance_count=Count("instances", filter=Q(instances__is_active=True))
        )
        params = self.request.query_params
        if params.get("include_inactive") != "1":
            queryset = queryset.filter(is_active=True)
        if value := params.get("department"):
            queryset = queryset.filter(department_id=value)
        if value := params.get("engine"):
            queryset = queryset.filter(engine=value)
        if value := params.get("env"):
            queryset = queryset.filter(env=value)
        if keyword := params.get("search"):
            queryset = queryset.filter(Q(name__icontains=keyword) | Q(code__icontains=keyword))
        return queryset.order_by("code")

    def perform_destroy(self, instance):
        deactivate_cluster(instance)


class DBInstanceViewSet(ApiModelViewSet):
    serializer_class = DBInstanceSerializer

    def get_queryset(self):
        active_credentials = Prefetch(
            "credentials",
            queryset=InstanceCredential.objects.filter(is_active=True).order_by("-version"),
            to_attr="active_credentials",
        )
        queryset = DBInstance.objects.select_related(
            "cluster", "cluster__department"
        ).prefetch_related(active_credentials)

        params = self.request.query_params
        if params.get("include_inactive") != "1":
            queryset = queryset.filter(is_active=True)
        if value := params.get("cluster"):
            queryset = queryset.filter(cluster_id=value)
        if value := params.get("status"):
            queryset = queryset.filter(status=value)
        if value := params.get("role"):
            queryset = queryset.filter(role=value)
        if value := params.get("department"):
            queryset = queryset.filter(cluster__department_id=value)
        if keyword := params.get("search"):
            queryset = queryset.filter(Q(name__icontains=keyword) | Q(host__icontains=keyword))
        return queryset.order_by("cluster__code", "name")

    def perform_create(self, serializer):
        instance = serializer.save()
        # 实例一落库就给一条 v1 凭据，不留"有资产没密码"的空档
        ensure_initial_credential(instance)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])

    @action(detail=True, methods=["post"], url_path="probe")
    def probe(self, request, pk=None):
        """主动探测实例 TCP 端口是否可达。"""
        instance = self.get_object()
        record = probe_instance(instance)
        return Response(ProbeRecordSerializer(record).data)

    @action(detail=True, methods=["get"], url_path="credentials")
    def credentials(self, request, pk=None):
        """凭据历史。默认只返回掩码，传 ?reveal=1 才解密。"""
        instance = self.get_object()
        queryset = instance.credentials.order_by("-version")
        reveal = request.query_params.get("reveal") == "1"
        serializer = InstanceCredentialSerializer(queryset, many=True, context={"reveal": reveal})
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="rotate")
    def rotate(self, request, pk=None):
        """手动触发一次轮换，不必等到下一个周期。"""
        instance = self.get_object()
        force = str(request.data.get("force", "")).lower() in {"1", "true", "yes"}
        credential = rotate_instance_credential(
            instance,
            batch=request.data.get("batch") or None,
            force=force,
        )
        if credential is None:
            return Response({"rotated": False, "reason": "本批次已轮换过，跳过"})
        return Response(
            {
                "rotated": True,
                "credential": InstanceCredentialSerializer(credential).data,
            }
        )
