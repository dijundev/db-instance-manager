from rest_framework import serializers

from apps.assets.models import Cluster, DBInstance, InstanceCredential, ProbeRecord


class ClusterSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    instance_count = serializers.SerializerMethodField()

    class Meta:
        model = Cluster
        fields = [
            "id",
            "name",
            "code",
            "department",
            "department_name",
            "engine",
            "env",
            "description",
            "is_active",
            "instance_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_department(self, value):
        if not value.is_active:
            raise serializers.ValidationError("归属部门已停用，不能新增集群")
        return value

    def get_instance_count(self, obj) -> int:
        annotated = getattr(obj, "active_instance_count", None)
        if isinstance(annotated, int):
            return annotated
        return obj.instances.filter(is_active=True).count()


class DBInstanceSerializer(serializers.ModelSerializer):
    cluster_name = serializers.CharField(source="cluster.name", read_only=True)
    cluster_code = serializers.CharField(source="cluster.code", read_only=True)
    department_id = serializers.IntegerField(source="cluster.department_id", read_only=True)
    department_name = serializers.CharField(source="cluster.department.name", read_only=True)
    current_credential_version = serializers.SerializerMethodField()

    class Meta:
        model = DBInstance
        fields = [
            "id",
            "name",
            "cluster",
            "cluster_name",
            "cluster_code",
            "department_id",
            "department_name",
            "host",
            "port",
            "role",
            "status",
            "is_active",
            "tags",
            "current_credential_version",
            "created_at",
            "updated_at",
        ]
        # status 只由探测结果回写，不允许接口直接改
        read_only_fields = ["id", "status", "created_at", "updated_at"]

    def validate_cluster(self, value):
        if not value.is_active:
            raise serializers.ValidationError("归属集群已停用，不能新增实例")
        return value

    def validate_port(self, value: int) -> int:
        if not 1 <= value <= 65535:
            raise serializers.ValidationError("端口必须在 1–65535 之间")
        return value

    def get_current_credential_version(self, obj):
        active = getattr(obj, "active_credentials", None)
        if active is not None:
            return active[0].version if active else None
        credential = obj.credentials.filter(is_active=True).order_by("-version").first()
        return credential.version if credential else None


class InstanceCredentialSerializer(serializers.ModelSerializer):
    password = serializers.SerializerMethodField()

    class Meta:
        model = InstanceCredential
        fields = [
            "id",
            "instance",
            "username",
            "password",
            "version",
            "is_active",
            "rotate_batch",
            "rotated_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_password(self, obj) -> str:
        if not self.context.get("reveal"):
            return "********"
        try:
            return obj.reveal_password()
        except Exception:
            return "<解密失败>"


class ProbeRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProbeRecord
        fields = ["id", "instance", "reachable", "latency_ms", "error", "probed_at"]
        read_only_fields = fields
