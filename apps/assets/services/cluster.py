"""集群生命周期规则。"""

from apps.assets.models import Cluster
from apps.common.exceptions import ConflictError


def deactivate_cluster(cluster: Cluster) -> Cluster:
    """停用集群。下面还有启用中的实例时不允许停用。"""
    active_instances = cluster.instances.filter(is_active=True).count()
    if active_instances:
        raise ConflictError(f"集群下仍有 {active_instances} 个启用中的实例，请先停用实例后再操作")

    cluster.is_active = False
    cluster.save(update_fields=["is_active", "updated_at"])
    return cluster
