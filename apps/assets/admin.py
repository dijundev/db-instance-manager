from django.contrib import admin

from apps.assets.models import Cluster, DBInstance, InstanceCredential, ProbeRecord


class InstanceCredentialInline(admin.TabularInline):
    model = InstanceCredential
    extra = 0
    can_delete = False
    fields = ("username", "version", "is_active", "rotate_batch", "rotated_at", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None) -> bool:
        # 凭据只能由轮换任务产生，不允许后台手工插入
        return False


class ProbeRecordInline(admin.TabularInline):
    model = ProbeRecord
    extra = 0
    can_delete = False
    fields = ("reachable", "latency_ms", "error", "probed_at")
    readonly_fields = fields
    max_num = 10

    def has_add_permission(self, request, obj=None) -> bool:
        return False


@admin.register(Cluster)
class ClusterAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "department", "engine", "env", "is_active", "created_at")
    list_filter = ("engine", "env", "is_active", "department")
    search_fields = ("code", "name", "department__name")
    ordering = ("code",)


@admin.register(DBInstance)
class DBInstanceAdmin(admin.ModelAdmin):
    list_display = ("name", "cluster", "host", "port", "role", "status", "is_active", "updated_at")
    list_filter = ("status", "role", "is_active", "cluster__engine", "cluster__env")
    search_fields = ("name", "host", "cluster__code")
    list_select_related = ("cluster", "cluster__department")
    inlines = [InstanceCredentialInline, ProbeRecordInline]
    readonly_fields = ("status", "created_at", "updated_at")


@admin.register(InstanceCredential)
class InstanceCredentialAdmin(admin.ModelAdmin):
    list_display = ("instance", "username", "version", "is_active", "rotate_batch", "rotated_at")
    list_filter = ("is_active",)
    search_fields = ("instance__name", "instance__host", "username")
    list_select_related = ("instance",)
    readonly_fields = ("password_cipher",)

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(ProbeRecord)
class ProbeRecordAdmin(admin.ModelAdmin):
    list_display = ("instance", "reachable", "latency_ms", "error", "probed_at")
    list_filter = ("reachable", "error")
    search_fields = ("instance__name", "instance__host")
    list_select_related = ("instance",)

    def has_add_permission(self, request) -> bool:
        return False
