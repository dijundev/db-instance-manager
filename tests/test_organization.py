import pytest

from apps.organization.models import Department

pytestmark = pytest.mark.django_db


def test_create_department(api_client):
    response = api_client.post(
        "/api/v1/departments/",
        {"name": "风控中心", "code": "risk", "owner": "李四"},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["code"] == 0
    assert body["data"]["code"] == "risk"


def test_duplicate_code_rejected(api_client, department):
    response = api_client.post(
        "/api/v1/departments/",
        {"name": "另一个部门", "code": department.code},
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["code"] == 40000


def test_list_excludes_inactive_by_default(api_client, department):
    Department.objects.create(name="旧部门", code="legacy", is_active=False)

    body = api_client.get("/api/v1/departments/").json()
    assert [item["code"] for item in body["data"]["results"]] == ["payment"]

    body = api_client.get("/api/v1/departments/?include_inactive=1").json()
    assert [item["code"] for item in body["data"]["results"]] == ["legacy", "payment"]


def test_delete_is_soft(api_client, department):
    response = api_client.delete(f"/api/v1/departments/{department.pk}/")
    assert response.status_code == 204

    department.refresh_from_db()
    assert department.is_active is False
    # 记录仍在，不做物理删除
    assert Department.objects.filter(pk=department.pk).exists()


def test_cannot_deactivate_department_with_active_cluster(api_client, cluster):
    response = api_client.delete(f"/api/v1/departments/{cluster.department_id}/")
    assert response.status_code == 409
    assert "集群" in response.json()["message"]


def test_search_by_name(api_client, department, other_department):
    body = api_client.get("/api/v1/departments/?search=支付").json()
    assert body["data"]["count"] == 1
