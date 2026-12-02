"""探测接口测试。

全部 mock socket，不打真实网络——测试结果不能依赖当前机器能否连外网。
"""

from unittest.mock import MagicMock, patch

import pytest

from apps.assets.models import DBInstance, ProbeRecord

pytestmark = pytest.mark.django_db

PROBE_PATH = "apps.assets.services.probe.socket.create_connection"


@patch(PROBE_PATH)
def test_probe_success(mock_connect, api_client, instance):
    mock_connect.return_value = MagicMock()

    response = api_client.post(f"/api/v1/instances/{instance.pk}/probe/")
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["reachable"] is True
    assert data["error"] == ""
    assert data["latency_ms"] is not None and data["latency_ms"] >= 0

    instance.refresh_from_db()
    assert instance.status == DBInstance.STATUS_ONLINE
    assert ProbeRecord.objects.filter(instance=instance, reachable=True).count() == 1


@patch(PROBE_PATH)
def test_probe_timeout(mock_connect, api_client, instance):
    mock_connect.side_effect = TimeoutError

    data = api_client.post(f"/api/v1/instances/{instance.pk}/probe/").json()["data"]
    assert data["reachable"] is False
    assert data["error"] == ProbeRecord.ERROR_TIMEOUT

    instance.refresh_from_db()
    assert instance.status == DBInstance.STATUS_OFFLINE


@patch(PROBE_PATH)
def test_probe_connection_refused(mock_connect, api_client, instance):
    mock_connect.side_effect = ConnectionRefusedError

    data = api_client.post(f"/api/v1/instances/{instance.pk}/probe/").json()["data"]
    assert data["reachable"] is False
    assert data["error"] == ProbeRecord.ERROR_REFUSED


@patch(PROBE_PATH)
def test_probe_dns_failure(mock_connect, api_client, instance):
    import socket

    mock_connect.side_effect = socket.gaierror

    data = api_client.post(f"/api/v1/instances/{instance.pk}/probe/").json()["data"]
    assert data["reachable"] is False
    assert data["error"] == ProbeRecord.ERROR_DNS


@patch(PROBE_PATH)
def test_probe_uses_configured_timeout(mock_connect, api_client, instance, settings):
    settings.PROBE_TIMEOUT_SECONDS = 1.5
    mock_connect.return_value = MagicMock()

    api_client.post(f"/api/v1/instances/{instance.pk}/probe/")

    _args, kwargs = mock_connect.call_args
    assert kwargs["timeout"] == 1.5


@patch(PROBE_PATH)
def test_each_probe_appends_record(mock_connect, api_client, instance):
    mock_connect.return_value = MagicMock()

    api_client.post(f"/api/v1/instances/{instance.pk}/probe/")
    api_client.post(f"/api/v1/instances/{instance.pk}/probe/")

    assert ProbeRecord.objects.filter(instance=instance).count() == 2
