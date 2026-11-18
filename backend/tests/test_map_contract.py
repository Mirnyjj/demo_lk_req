import pytest
from django.contrib.auth.models import User
from django.test import Client, override_settings


@pytest.mark.django_db
def test_map_applies_report_filter_before_bbox_and_limits_features(demo, send_report):
    from reports.models import Report
    from reports.processing import process_report

    send_report(demo[0], "heat")
    send_report(demo[1], "water", description="Нет горячей воды")
    for report in Report.objects.all():
        process_report(report.pk, report.processing_revision)
    client = Client()
    client.force_login(User.objects.create_superuser("map-admin"))
    query = dict(view="reports", service="HEATING", bbox="50,53,51,54")
    response = client.get("/api/v1/dispatch/map", query)
    assert response.status_code == 200
    markers = response.json()["layers"]["buildings"]["features"]
    assert [marker["properties"]["building_id"] for marker in markers] == [demo[0].pk]
    assert "Батареи холодные" not in response.content.decode()

    with override_settings(MAP_OBJECT_LIMIT=1):
        crowded = client.get("/api/v1/dispatch/map", query)
    assert crowded.status_code == 400
    assert crowded.json()["code"] == "MAP_TOO_DENSE"
    assert (
        client.get("/api/v1/dispatch/reports", {"service": "HEATING"}).json()["count"]
        == 1
    )
