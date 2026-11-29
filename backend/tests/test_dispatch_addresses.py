import pytest
from django.contrib.auth.models import Group, User
from django.test import Client

from catalog.models import Building, BuildingService, District
from events.models import AuditEvent

URL = "/api/v1/dispatch/buildings"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "query",
    [
        "г. Теплогород, ул. Центральная, д. 1",
        "город Теплогород, улица Центральная, дом 1",
    ],
)
def test_catalog_finds_house_by_formatted_address(client, demo, query):
    response = client.get("/api/v1/public/addresses", {"q": query})

    assert response.status_code == 200
    assert [match["id"] for match in response.json()] == [demo[0].pk]


@pytest.mark.django_db
def test_dispatcher_creates_building_and_adds_services_without_duplicate_audits(demo):
    district = demo[0].district
    body = {
        "city": district.city,
        "district_id": district.pk,
        "street": "Новая",
        "number": "5",
        "longitude": 50.4,
        "latitude": 53.6,
        "services": ["POWER", "WASTEWATER"],
    }
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]

    def create(payload):
        return client.post(
            URL, payload, content_type="application/json", HTTP_X_CSRFTOKEN=csrf
        )

    assert create(body).status_code == 401
    staff = User.objects.create_user("dispatcher")
    client.force_login(staff)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    assert create(body).status_code == 403
    staff.groups.add(Group.objects.create(name="dispatchers"))

    assert client.post(URL, body, content_type="application/json").status_code == 403
    assert create({**body, "longitude": 181}).status_code == 400
    assert create({**body, "city": "Другой город"}).status_code == 400
    assert create({**body, "district_id": district.pk + 1}).status_code == 400
    assert create({**body, "services": ["GAS"]}).status_code == 400
    assert Building.objects.count() == 2
    created = create(body)
    assert created.status_code == 201
    assert created.json()["services"] == ["POWER", "WASTEWATER"]
    assert created.json()["coordinates"] == [50.4, 53.6]
    assert create(body).json() == created.json()
    assert Building.objects.count() == 3
    assert AuditEvent.objects.filter(entity_type="building", actor=staff).count() == 1

    other = District.objects.create(name="Другой район", city=district.city)
    assert create({**body, "district_id": other.pk}).status_code == 409
    assert create({**body, "longitude": 50.5}).status_code == 409
    added = create({**body, "services": ["COLD_WATER"]})
    assert added.status_code == 200
    assert added.json()["id"] == created.json()["id"]
    assert added.json()["services"] == ["COLD_WATER", "POWER", "WASTEWATER"]
    assert set(
        BuildingService.objects.filter(building_id=added.json()["id"]).values_list(
            "service", flat=True
        )
    ) == {"POWER", "WASTEWATER", "COLD_WATER"}
    assert AuditEvent.objects.filter(entity_type="building", actor=staff).count() == 2
