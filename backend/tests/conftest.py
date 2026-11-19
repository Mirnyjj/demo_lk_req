from uuid import uuid4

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
def resident_client():
    from django.contrib.auth import get_user_model

    from reports.models import ReporterSession
    from residents.models import ResidentProfile

    def create(building, *, services=None, client=None):
        username = uuid4().hex
        user = get_user_model().objects.create_user(username=username)
        ResidentProfile.objects.create(
            user=user,
            reporter_session=ReporterSession.objects.create(),
            account_number=f"{user.pk:012d}",
            full_name="Тестовый житель",
            email=f"{username}@example.com",
            building=building,
            services=list(building.services.values_list("service", flat=True))
            if services is None
            else services,
        )
        if client is None:
            client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        return client

    return create


@pytest.fixture
def send_report(resident_client):
    from reports.classifier import classify

    def send(building, key, client=None, description="Батареи холодные"):
        service = classify(description) or "HEATING"
        if client is None or "_auth_user_id" not in client.session:
            client = resident_client(building, client=client)
        csrf = client.get("/api/v1/public/session").json()["csrf_token"]
        profile = client.get("/api/v1/resident/profile").json()
        if (
            profile["address"]["id"] != building.pk
            or service not in profile["services"]
        ):
            changed = client.patch(
                "/api/v1/resident/profile",
                {"building_id": building.pk, "services": [service]},
                content_type="application/json",
                HTTP_X_CSRFTOKEN=csrf,
            )
            assert changed.status_code == 200
        response = client.post(
            "/api/v1/public/reports",
            {
                "building_id": building.pk,
                "description": description,
                "service": service,
            },
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_IDEMPOTENCY_KEY=key,
        )
        assert response.status_code == 201
        return client, response.json()["status_url"]

    return send
