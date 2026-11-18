import pytest
from django.test import Client


@pytest.fixture(autouse=True)
def isolate_broker(settings):
    settings.OUTBOX_FAST_DELIVERY = False


@pytest.fixture
def demo(db):
    from catalog.models import Building, BuildingService, District, ServiceZone

    district = District.objects.create(city="Теплогород", name="Северный")
    zone = ServiceZone.objects.create(
        district=district,
        code="С-1",
        geometry={
            "type": "Polygon",
            "coordinates": [[[50, 53], [51, 53], [51, 54], [50, 54], [50, 53]]],
        },
    )
    houses = [
        Building.objects.create(
            district=district,
            street="Центральная",
            number=str(number),
            longitude=50.5,
            latitude=53.5,
        )
        for number in (1, 2)
    ]
    for house in houses:
        for service in ("HEATING", "HOT_WATER"):
            BuildingService.objects.create(building=house, zone=zone, service=service)
    return houses


@pytest.fixture
def send_report():
    def send(building, key, client=None, description="Батареи холодные"):
        if client is None:
            client = Client(enforce_csrf_checks=True)
        csrf = client.get("/api/v1/public/session").json()["csrf_token"]
        response = client.post(
            "/api/v1/public/reports",
            {"building_id": building.pk, "description": description},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_IDEMPOTENCY_KEY=key,
        )
        assert response.status_code == 201
        return client, response.json()["status_url"]

    return send
