from django.contrib import admin

from apps.organization.models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "owner", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "owner")
    ordering = ("code",)
