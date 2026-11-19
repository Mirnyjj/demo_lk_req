import io
import json
from urllib.error import URLError

import pytest
from django.test import Client

from catalog.models import Building, BuildingService

ADDRESS_URL = "/api/v1/public/addresses"
RESOLVE_URL = f"{ADDRESS_URL}/resolve"


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("DADATA_API_KEY", "private-test-key")
    monkeypatch.setenv("DADATA_SEARCH_CITY", "Теплогород")
    requests = []

    def open_request(request, *, timeout):
        payload = json.loads(request.data)
        requests.append(payload)
        number = "7" if "17" not in payload["query"] else "17"
        suggestion = {
            "value": f"г Теплогород, ул Новая, д {number}",
            "unrestricted_value": f"г Теплогород, ул Новая, д {number}",
            "data": {
                "city": "Теплогород",
                "city_district": "Северный",
                "street": "Новая",
                "house": number,
                "house_fias_id": number,
                "fias_level": "8",
                "geo_lon": None,
                "geo_lat": None,
                "qc_geo": None,
            },
        }
        if payload["count"] == 1:
            suggestion["data"].update(
                geo_lon="50.6" if number == "7" else "52",
                geo_lat="53.4",
                qc_geo="0",
            )
        return io.BytesIO(json.dumps({"suggestions": [suggestion]}).encode())

    monkeypatch.setattr("urllib.request.urlopen", open_request)
    return requests


def resolve(client, suggestion, csrf=None):
    return client.post(
        RESOLVE_URL,
        {"suggestion": suggestion},
        content_type="application/json",
        **({"HTTP_X_CSRFTOKEN": csrf} if csrf else {}),
    )


@pytest.mark.django_db
def test_select_address_uses_precise_coordinates_without_assigning_services(
    demo, provider
):
    BuildingService.objects.filter(service="HOT_WATER").delete()
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    matches = client.get(ADDRESS_URL, {"q": "Новая 7", "include_external": "1"})
    assert matches.status_code == 200
    [item] = matches.json()
    assert item["id"] is None
    assert Building.objects.count() == 2

    selected = resolve(client, item["suggestion"], csrf)
    assert selected.status_code == 200
    house = selected.json()
    assert house["coordinates"] == [50.6, 53.4]
    assert house["services"] == []
    assert resolve(client, item["suggestion"], csrf).json() == house
    assert Building.objects.count() == 3
    assert provider[1]["query"] == "г Теплогород, ул Новая, д 7"


@pytest.mark.django_db
def test_outside_coverage_has_coordinates_and_no_services(
    demo, provider, resident_client
):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    [item] = client.get(ADDRESS_URL, {"q": "Новая 17", "include_external": "1"}).json()
    selected = resolve(client, item["suggestion"], csrf)
    assert selected.status_code == 200
    assert selected.json()["coordinates"] == [52, 53.4]
    assert selected.json()["services"] == []
    client = resident_client(Building.objects.get(pk=selected.json()["id"]))
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    report = client.post(
        "/api/v1/public/reports",
        {
            "building_id": selected.json()["id"],
            "description": "Батареи холодные",
            "service": "HEATING",
        },
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        HTTP_IDEMPOTENCY_KEY="outside-coverage",
    )
    assert report.status_code == 400
    assert report.json()["code"] == "ADDRESS_NOT_SERVED"


@pytest.mark.django_db
def test_address_resolution_requires_csrf_and_untampered_suggestion(demo, provider):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    [item] = client.get(ADDRESS_URL, {"q": "Новая 7", "include_external": "1"}).json()
    token = item["suggestion"]
    assert resolve(client, token).status_code == 403
    assert resolve(client, token + "!", csrf).status_code == 400
    assert Building.objects.count() == 2
    assert len(provider) == 1


@pytest.mark.django_db
def test_provider_outage_preserves_local_addresses(demo, monkeypatch):
    monkeypatch.setenv("DADATA_API_KEY", "private-test-key")

    def unavailable(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", unavailable)
    client = Client()
    urls = {"include_external": "1", "q": "Центральная"}
    assert [row["id"] for row in client.get(ADDRESS_URL, urls).json()] == [
        house.pk for house in demo
    ]
    urls["q"] = "Новая 7"
    assert client.get(ADDRESS_URL, urls).status_code == 503


def test_map_config_contains_only_browser_key(client, monkeypatch):
    monkeypatch.setenv("DADATA_API_KEY", "private-test-key")
    monkeypatch.setenv("YANDEX_MAPS_API_KEY", "browser-key")
    response = client.get("/api/v1/public/map-config")
    assert response.status_code == 200
    assert response.json() == {"yandex_api_key": "browser-key"}
