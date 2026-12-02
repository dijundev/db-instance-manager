import pytest
from rest_framework.test import APIClient

from apps.assets.models import Cluster, DBInstance
from apps.organization.models import Department


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def department(db) -> Department:
    return Department.objects.create(name="支付中心", code="payment", owner="张三")


@pytest.fixture
def other_department(db) -> Department:
    return Department.objects.create(name="风控中心", code="risk", owner="李四")


@pytest.fixture
def cluster(department) -> Cluster:
    return Cluster.objects.create(
        name="支付主集群",
        code="payment-core",
        department=department,
        engine=Cluster.ENGINE_MYSQL,
        env=Cluster.ENV_PROD,
    )


@pytest.fixture
def other_cluster(department) -> Cluster:
    return Cluster.objects.create(
        name="支付缓存集群",
        code="payment-cache",
        department=department,
        engine=Cluster.ENGINE_REDIS,
        env=Cluster.ENV_TEST,
    )


@pytest.fixture
def instance(cluster) -> DBInstance:
    return DBInstance.objects.create(
        name="pay-mysql-01",
        cluster=cluster,
        host="10.0.0.11",
        port=3306,
    )
