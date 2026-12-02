from django.contrib import admin

from apps.statistics.models import InstanceStatsDaily


@admin.register(InstanceStatsDaily)
class InstanceStatsDailyAdmin(admin.ModelAdmin):
    list_display = ("stat_date", "department", "cluster", "instance_count", "online_count", "online_rate")
    list_filter = ("stat_date", "department")
    search_fields = ("department__name", "cluster__code")
    list_select_related = ("department", "cluster")
    readonly_fields = ("created_at", "updated_at")

    def has_add_permission(self, request) -> bool:
        # 统计结果由定时任务写入，后台只读
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
