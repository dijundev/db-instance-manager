"""部门相关业务规则。"""

from apps.common.exceptions import ConflictError
from apps.organization.models import Department


def deactivate_department(department: Department) -> Department:
    """停用部门。下面还有启用的集群时不允许停用，避免资产悬空。"""
    active_clusters = department.clusters.filter(is_active=True).count()
    if active_clusters:
        raise ConflictError(f"部门下仍有 {active_clusters} 个启用中的集群，请先停用集群后再操作")

    department.is_active = False
    department.save(update_fields=["is_active", "updated_at"])
    return department
