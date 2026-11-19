import pytest
from acceptance_support import make_incident
from django.contrib.auth.models import User
from django.test import Client, override_settings

from catalog.models import Building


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
    markers = response.json()["layers"]["heatmap"]["features"]
    assert {
        marker["properties"]["building_id"]: marker["properties"]["report_count"]
        for marker in markers
    } == {demo[0].pk: 1, demo[1].pk: 0}
    assert "Батареи холодные" not in response.content.decode()

    with override_settings(MAP_OBJECT_LIMIT=1):
        crowded = client.get("/api/v1/dispatch/map", query)
    assert crowded.status_code == 400
    assert crowded.json()["code"] == "MAP_TOO_DENSE"
    assert (
        client.get("/api/v1/dispatch/reports", {"service": "HEATING"}).json()["count"]
        == 1
    )


@pytest.mark.django_db
def test_dispatch_and_catalog_contracts_use_address_and_district(demo, send_report):
    first, second = demo
    second.longitude, second.latitude = 51, 54
    second.save()
    Building.objects.create(
        district=first.district, street="Новая", number="1", longitude=30, latitude=40
    )
    incident = make_incident(demo, send_report)
    client = Client()
    client.force_login(User.objects.create_superuser("catalog-admin"))
    prefix = "/api/v1/dispatch"

    catalog = client.get(f"{prefix}/catalog").json()
    assert catalog["bbox"] == [50.5, 53.5, 51, 54]
    assert [row["id"] for row in catalog["districts"]] == [first.district_id]
    assert "zones" not in catalog

    filters = {"district_id": first.district_id, "zone_id": 999999}
    incidents = client.get(f"{prefix}/incidents", filters).json()
    assert incidents["count"] == 1
    detail = client.get(f"{prefix}/incidents/{incident.pk}").json()
    assert detail["building_id"] == first.pk
    assert detail["district"] == first.district.name
    assert "zone_id" not in detail and "zone" not in detail
    assert {row["original_building_id"] for row in detail["memberships"]} == {first.pk}
    reports = client.get(f"{prefix}/reports", filters).json()
    assert reports["count"] == 3
    assert all("zone_id" not in row and "zone" not in row for row in reports["results"])

    data = client.get(f"{prefix}/map", {**filters, "bbox": "50,53,52,55"}).json()
    assert "zone_id" not in data["filters"]
    assert set(data["layers"]) == {"heatmap"}
    by_house = {
        row["properties"]["building_id"]: row["properties"]
        for row in data["layers"]["heatmap"]["features"]
    }
    assert by_house[first.pk]["incident_ids"] == [str(incident.pk)]
    assert by_house[first.pk]["report_count"] == 3
    assert by_house[first.pk]["intensity"] == 0.3
    assert by_house[second.pk]["report_count"] == 0
