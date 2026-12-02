from rest_framework import serializers

from apps.statistics.models import InstanceStatsDaily


class InstanceStatsDailySerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    cluster_name = serializers.CharField(source="cluster.name", read_only=True)
    cluster_code = serializers.CharField(source="cluster.code", read_only=True)
    online_rate = serializers.FloatField(read_only=True)

    class Meta:
        model = InstanceStatsDaily
        fields = [
            "id",
            "stat_date",
            "department",
            "department_name",
            "department_code",
            "cluster",
            "cluster_name",
            "cluster_code",
            "instance_count",
            "online_count",
            "online_rate",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
