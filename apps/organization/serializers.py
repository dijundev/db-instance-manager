from rest_framework import serializers

from apps.organization.models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    active_cluster_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "owner",
            "is_active",
            "active_cluster_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_active_cluster_count(self, obj) -> int:
        # 列表接口已 annotate，这里优先用注解值，避免逐行 COUNT
        annotated = getattr(obj, "active_cluster_count", None)
        if isinstance(annotated, int):
            return annotated
        return obj.clusters.filter(is_active=True).count()
