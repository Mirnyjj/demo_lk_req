from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone

from dispatch.models import Incident
from reports.models import Report, ReporterSession
from reports.processing import process_report

pytestmark = pytest.mark.django_db


def test_grouping_requires_three_people_for_one_building_and_service(demo, send_report):
    house, neighbor = demo
    resident, _ = send_report(house, "one")
    send_report(house, "repeat", resident)
    send_report(house, "two")
    send_report(neighbor, "next-door")
    send_report(house, "other-service", description="Нет горячей воды")
    for report in Report.objects.order_by("received_at"):
        process_report(report.pk, report.processing_revision)
    assert not Incident.objects.exists()

    send_report(house, "three")
    report = Report.objects.latest("received_at")
    process_report(report.pk, report.processing_revision)
    incident = Incident.objects.get()
    assert incident.vote_count == 3
    assert incident.vote_building_ids == [house.pk]
    assert incident.memberships.count() == 4
    assert set(
        Report.objects.filter(state="WAITING_CLUSTER").values_list(
            "building_id", "service"
        )
    ) == {(neighbor.pk, "HEATING"), (house.pk, "HOT_WATER")}


def test_dispatch_registration_saves_address_outside_former_boundaries(demo):
    client = Client()
    client.force_login(User.objects.create_superuser("address-admin"))
    district = demo[0].district
    response = client.post(
        "/api/v1/dispatch/buildings",
        {
            "city": district.city,
            "district_id": district.pk,
            "street": "Новая",
            "number": "7",
            "longitude": 0,
            "latitude": 0,
            "services": ["HEATING"],
        },
        content_type="application/json",
    )
    assert response.status_code == 201
    assert response.json()["coordinates"] == [0, 0]
    assert response.json()["services"] == ["HEATING"]
    assert "zone_id" not in response.json()


@pytest.mark.parametrize("state", [None, "OPEN"])
def test_heatmap_counts_unclustered_active_reports_and_includes_zeroes(
    demo, send_report, state
):
    first, second = demo
    second.longitude = 51
    second.save()
    send_report(first, "current")
    send_report(first, "completed")
    send_report(first, "resolved")
    send_report(first, "current-water", description="Нет горячей воды")
    first_report, completed, resolved, _ = Report.objects.order_by("received_at")
    Report.objects.filter(pk=completed.pk).update(state="REPAIR_COMPLETED")
    Report.objects.filter(pk=resolved.pk).update(state="INCIDENT_RESOLVED")
    client = Client()
    url = "/api/v1/dispatch/map"
    query = {"bbox": "50.5,53.5,51,54", "service": "HEATING"}
    if state:
        query["state"] = state
    assert client.get(url, query).status_code == 401
    client.force_login(User.objects.create_user("regular-user"))
    assert client.get(url, query).status_code == 403
    client.force_login(User.objects.create_superuser("heatmap-admin"))
    response = client.get(url, query)
    assert response.status_code == 200
    data = response.json()
    assert data["scale"] == {"min": 0, "max": 10}
    features = data["layers"]["heatmap"]["features"]
    buildings = {item["properties"]["building_id"]: item for item in features}
    assert set(buildings) == {first.pk, second.pk}
    assert buildings[first.pk]["properties"]["report_count"] == 1
    assert buildings[first.pk]["properties"]["intensity"] == 0.1
    assert buildings[first.pk]["properties"]["report_ids"] == [str(first_report.pk)]
    assert buildings[second.pk]["properties"]["report_count"] == 0
    assert buildings[second.pk]["properties"]["intensity"] == 0
    assert buildings[second.pk]["geometry"]["coordinates"] == [51, 53.5]


@pytest.mark.parametrize(("count", "intensity"), [(9, 0.9), (10, 1), (11, 1)])
def test_heatmap_caps_intensity_without_capping_report_count(demo, count, intensity):
    house = demo[0]
    reporter = ReporterSession.objects.create()
    expires = timezone.now() + timedelta(days=30)
    Report.objects.bulk_create(
        [
            Report(
                building=house,
                reporter_session=reporter,
                service="HEATING",
                state=Report.State.WAITING_CLUSTER,
                classification_source=Report.Classification.RESIDENT,
                expires_at=expires,
            )
            for _ in range(count)
        ]
    )
    client = Client()
    client.force_login(User.objects.create_superuser("heatmap-scale"))
    response = client.get("/api/v1/dispatch/map", {"bbox": "50,53,52,54"})
    assert response.status_code == 200
    point = next(
        item["properties"]
        for item in response.json()["layers"]["heatmap"]["features"]
        if item["properties"]["building_id"] == house.pk
    )
    assert point["report_count"] == count
    assert point["intensity"] == intensity
