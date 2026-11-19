import pytest
from django.contrib.auth.models import Group, User
from django.test import Client

from catalog.models import Building, BuildingService, District, ServiceZone
from dispatch.models import IncidentBucket
from events.models import AuditEvent

URL = "/api/v1/dispatch/buildings"


@pytest.mark.django_db
def test_dispatcher_creates_building_and_adds_services_without_duplicate_audits(demo):
    district = demo[0].district
    zone = district.zones.get()
    body = {
        "city": district.city,
        "district_id": district.pk,
        "street": "Новая",
        "number": "5",
        "longitude": 50.4,
        "latitude": 53.6,
        "zone_id": zone.pk,
        "services": ["POWER", "WASTEWATER"],
    }
    client = Client()

    def create(payload):
        return client.post(URL, payload, content_type="application/json")

    assert create(body).status_code == 401
    staff = User.objects.create_user("dispatcher")
    client.force_login(staff)
    assert create(body).status_code == 403
    staff.groups.add(Group.objects.create(name="dispatchers"))

    assert create({**body, "longitude": 51.1}).status_code == 400
    assert create({**body, "city": "Другой город"}).status_code == 400
    assert create({**body, "services": ["GAS"]}).status_code == 400
    assert Building.objects.count() == 2
    created = create(body)
    assert created.status_code == 201
    assert created.json()["services"] == ["POWER", "WASTEWATER"]
    assert created.json()["coordinates"] == [50.4, 53.6]
    assert create(body).json() == created.json()
    assert Building.objects.count() == 3
    assert AuditEvent.objects.filter(entity_type="building", actor=staff).count() == 1

    added = create({**body, "services": ["COLD_WATER"]})
    assert added.status_code == 200
    assert added.json()["id"] == created.json()["id"]
    assert added.json()["services"] == ["COLD_WATER", "POWER", "WASTEWATER"]
    assert set(
        IncidentBucket.objects.filter(zone=zone).values_list("service", flat=True)
    ) >= {"POWER", "WASTEWATER", "COLD_WATER"}
    assert AuditEvent.objects.filter(entity_type="building", actor=staff).count() == 2


@pytest.fixture
def staff_client():
    staff = User.objects.create_user("zone-dispatcher")
    staff.groups.add(Group.objects.create(name="dispatchers"))
    client = Client(enforce_csrf_checks=True)
    client.force_login(staff)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    return client, csrf


def automatic_payload(district, longitude, latitude):
    return {
        "city": district.city,
        "district_id": district.pk,
        "street": "Новая",
        "number": "5",
        "longitude": longitude,
        "latitude": latitude,
        "services": ["POWER"],
    }


def save_address(staff_client, body):
    client, token = staff_client
    return client.post(
        URL, body, content_type="application/json", HTTP_X_CSRFTOKEN=token
    )


@pytest.mark.django_db
def test_automatic_zone_includes_boundary_with_zero_coordinates(staff_client):
    polygon = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
    }
    district = District.objects.create(city="Город", name="Южный")
    zone = ServiceZone.objects.create(district=district, code="S", geometry=polygon)
    other = District.objects.create(city=district.city, name="Северный")
    ServiceZone.objects.create(district=other, code="N", geometry=polygon)
    body = automatic_payload(district, 0, 0)

    assert (
        staff_client[0].post(URL, body, content_type="application/json").status_code
        == 403
    )
    created = save_address(staff_client, body)
    assert created.status_code == 201
    assert created.json()["zone_id"] == zone.pk
    assert created.json()["coordinates"] == [0, 0]
    assert (
        BuildingService.objects.get(building_id=created.json()["id"]).zone_id == zone.pk
    )
    assert IncidentBucket.objects.filter(zone=zone, service="POWER").exists()
    repeated = save_address(staff_client, body)
    assert repeated.status_code == 200
    assert repeated.json()["id"] == created.json()["id"]
    assert AuditEvent.objects.filter(entity_type="building").count() == 1


@pytest.mark.parametrize(
    "covering,status,code",
    [(False, 400, "ADDRESS_OUTSIDE_ZONE"), (True, 409, "AMBIGUOUS_ADDRESS_ZONE")],
)
@pytest.mark.django_db
def test_automatic_zone_refuses_missing_or_ambiguous_coverage(
    demo, staff_client, covering, status, code
):
    district = demo[0].district
    zone = district.zones.get()
    if covering:
        ServiceZone.objects.create(district=district, code="S2", geometry=zone.geometry)
    body = automatic_payload(district, 50.6 if covering else 51.5, 53.6)
    service_count = BuildingService.objects.count()
    response = save_address(staff_client, body)
    assert response.status_code == status
    assert response.json()["code"] == code
    assert not Building.objects.filter(street=body["street"]).exists()
    assert BuildingService.objects.count() == service_count
    assert not IncidentBucket.objects.exists()
    assert not AuditEvent.objects.filter(entity_type="building").exists()

    if covering:
        explicit = save_address(staff_client, {**body, "zone_id": zone.pk})
        assert explicit.status_code == 201
        assert explicit.json()["zone_id"] == zone.pk
