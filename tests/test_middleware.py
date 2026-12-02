import pytest

from apps.common.models import RequestMetric

pytestmark = pytest.mark.django_db


def test_duration_header_present(api_client):
    response = api_client.get("/healthz")
    assert response.status_code == 200
    assert "X-Request-Duration-Ms" in response
    assert float(response["X-Request-Duration-Ms"]) >= 0


def test_metric_persisted_when_enabled(api_client, settings):
    settings.REQUEST_TIMING_PERSIST = True

    api_client.get("/api/v1/departments/")

    metric = RequestMetric.objects.latest("created_at")
    assert metric.path == "/api/v1/departments/"
    assert metric.method == "GET"
    assert metric.status_code == 200
    assert metric.duration_ms >= 0


def test_metric_not_persisted_when_disabled(api_client, settings):
    settings.REQUEST_TIMING_PERSIST = False

    api_client.get("/api/v1/departments/")
    assert RequestMetric.objects.count() == 0


def test_error_request_also_recorded(api_client, settings):
    settings.REQUEST_TIMING_PERSIST = True

    api_client.get("/api/v1/departments/999999/")

    metric = RequestMetric.objects.latest("created_at")
    assert metric.status_code == 404


def test_slow_request_logged(api_client, settings, caplog):
    settings.REQUEST_TIMING_PERSIST = False
    settings.SLOW_REQUEST_MS = 0  # 任何请求都算慢

    with caplog.at_level("WARNING", logger="apps.common.request"):
        api_client.get("/healthz")

    assert any("slow request" in record.message for record in caplog.records)


def test_static_prefix_skipped(api_client, settings):
    settings.REQUEST_TIMING_PERSIST = True

    api_client.get("/static/not-exist.css")

    assert RequestMetric.objects.filter(path__startswith="/static/").count() == 0
