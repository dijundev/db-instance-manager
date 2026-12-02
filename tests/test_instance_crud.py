import pytest

from apps.assets.models import DBInstance

pytestmark = pytest.mark.django_db


def test_create_instance_generates_initial_credential(api_client, cluster):
    response = api_client.post(
        "/api/v1/instances/",
        {"name": "pay-mysql-02", "cluster": cluster.pk, "host": "10.0.0.12", "port": 3307},
        format="json",
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["status"] == "unknown"
    assert data["current_credential_version"] == 1
    assert data["cluster_code"] == cluster.code


def test_duplicate_host_port_rejected(api_client, instance):
    response = api_client.post(
        "/api/v1/instances/",
        {"name": "重复登记", "cluster": instance.cluster_id, "host": instance.host, "port": instance.port},
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["code"] == 40000


def test_port_out_of_range_rejected(api_client, cluster):
    response = api_client.post(
        "/api/v1/instances/",
        {"name": "bad-port", "cluster": cluster.pk, "host": "10.0.0.99", "port": 70000},
        format="json",
    )
    assert response.status_code == 400


def test_status_is_read_only(api_client, instance):
    response = api_client.patch(
        f"/api/v1/instances/{instance.pk}/",
        {"status": "online"},
        format="json",
    )
    assert response.status_code == 200
    instance.refresh_from_db()
    # 状态只由探测结果回写，接口改不动
    assert instance.status == DBInstance.STATUS_UNKNOWN


def test_cluster_delete_blocked_by_active_instance(api_client, instance):
    response = api_client.delete(f"/api/v1/clusters/{instance.cluster_id}/")
    assert response.status_code == 409
    assert "实例" in response.json()["message"]


def test_cluster_delete_succeeds_after_instance_soft_deleted(api_client, instance):
    api_client.delete(f"/api/v1/instances/{instance.pk}/")
    response = api_client.delete(f"/api/v1/clusters/{instance.cluster_id}/")
    assert response.status_code == 204


def test_inactive_cluster_cannot_accept_new_instance(api_client, other_cluster):
    other_cluster.is_active = False
    other_cluster.save(update_fields=["is_active"])

    response = api_client.post(
        "/api/v1/instances/",
        {"name": "x", "cluster": other_cluster.pk, "host": "10.0.0.77", "port": 6379},
        format="json",
    )
    assert response.status_code == 400
    assert "停用" in response.json()["message"]


def test_filter_by_department(api_client, instance, other_cluster):
    body = api_client.get(f"/api/v1/instances/?department={instance.cluster.department_id}").json()
    assert body["data"]["count"] == 1

    body = api_client.get("/api/v1/instances/?cluster=999999").json()
    assert body["data"]["count"] == 0
