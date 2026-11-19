import pytest
from django.contrib.auth.models import User
from django.test import Client

from events.models import AuditEvent, OutboxEvent


@pytest.mark.django_db
def test_address_changes_emit_monotonic_catalog_events_without_duplicate_or_invalid_save(
    demo,
):
    client = Client()
    client.force_login(User.objects.create_superuser("live-catalog"))
    body = {
        "city": demo[0].district.city,
        "district_id": demo[0].district_id,
        "street": "Живая",
        "number": "12",
        "longitude": 50.6,
        "latitude": 53.6,
        "services": ["HEATING"],
    }

    def save(data):
        return client.post(
            "/api/v1/dispatch/buildings", data, content_type="application/json"
        )

    events = OutboxEvent.objects.filter(type="ENTITY_CHANGED", entity_type="catalog")
    assert save(body).status_code == 201
    first = events.get()
    assert first.entity_id.int == 0
    assert first.revision == AuditEvent.objects.get(action="BUILDING_CREATED").pk
    assert save(body).status_code == 200
    assert events.count() == 1
    assert save({**body, "services": ["HEATING", "POWER"]}).status_code == 200
    second = events.exclude(pk=first.pk).get()
    assert second.revision > first.revision
    assert (
        second.revision == AuditEvent.objects.get(action="BUILDING_SERVICES_ADDED").pk
    )
    assert save({**body, "city": "Другой город"}).status_code == 400
    assert events.count() == 2
