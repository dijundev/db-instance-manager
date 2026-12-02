import pytest

from apps.assets.models import Cluster, DBInstance
from apps.statistics.models import InstanceStatsDaily
from apps.statistics.services import aggregate_daily_stats

pytestmark = pytest.mark.django_db


def test_aggregate_groups_by_department_and_cluster(department, cluster, other_cluster, instance):
    DBInstance.objects.create(
        name="pay-mysql-02", cluster=cluster, host="10.0.0.12", port=3306,
        status=DBInstance.STATUS_ONLINE,
    )
    DBInstance.objects.create(
        name="cache-01", cluster=other_cluster, host="10.0.0.21", port=6379,
    )

    written = aggregate_daily_stats()
    assert written == 2

    core = InstanceStatsDaily.objects.get(cluster=cluster)
    assert core.department_id == department.pk
    assert core.instance_count == 2
    assert core.online_count == 1

    cache = InstanceStatsDaily.objects.get(cluster=other_cluster)
    assert cache.instance_count == 1
    assert cache.online_count == 0


def test_aggregate_is_idempotent(cluster, instance):
    aggregate_daily_stats()
    aggregate_daily_stats()

    assert InstanceStatsDaily.objects.count() == 1
    assert InstanceStatsDaily.objects.get().instance_count == 1


def test_aggregate_ignores_inactive_instance(cluster, instance):
    DBInstance.objects.create(
        name="retired", cluster=cluster, host="10.0.0.13", port=3306, is_active=False
    )

    aggregate_daily_stats()
    assert InstanceStatsDaily.objects.get().instance_count == 1


def test_aggregate_ignores_inactive_cluster(cluster, instance):
    cluster.is_active = False
    cluster.save(update_fields=["is_active"])

    assert aggregate_daily_stats() == 0
    assert InstanceStatsDaily.objects.count() == 0


def test_aggregate_empty_dataset():
    assert aggregate_daily_stats() == 0
    assert InstanceStatsDaily.objects.count() == 0


def test_aggregate_specific_date(cluster, instance):
    from datetime import date

    target = date(2026, 12, 1)
    aggregate_daily_stats(target)

    assert InstanceStatsDaily.objects.get().stat_date == target


def test_stats_api_filters(api_client, cluster, instance):
    aggregate_daily_stats()

    body = api_client.get("/api/v1/statistics/daily/").json()
    assert body["code"] == 0
    assert body["data"]["count"] == 1
    row = body["data"]["results"][0]
    assert row["cluster_code"] == cluster.code
    assert row["department_code"] == cluster.department.code

    body = api_client.get(f"/api/v1/statistics/daily/?department={cluster.department_id}").json()
    assert body["data"]["count"] == 1

    body = api_client.get("/api/v1/statistics/daily/?department=99999").json()
    assert body["data"]["count"] == 0


def test_stats_api_is_read_only(api_client, cluster):
    response = api_client.post(
        "/api/v1/statistics/daily/",
        {"stat_date": "2026-12-01", "department": cluster.department_id, "cluster": cluster.pk},
        format="json",
    )
    assert response.status_code == 405


def test_online_rate_property(cluster):
    row = InstanceStatsDaily(instance_count=4, online_count=3)
    assert row.online_rate == 0.75
    assert InstanceStatsDaily().online_rate == 0.0
