import io
import json

import pytest
from django.core.cache import caches
from django.test import Client, override_settings
from redis.exceptions import ConnectionError as RedisConnectionError

from catalog.models import Building

ADDRESS_URL = "/api/v1/public/addresses"
RESOLVE_URL = f"{ADDRESS_URL}/resolve"
TEST_CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "address-rate-limit-default",
    },
    "auth_rate_limit": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "address-rate-limit-tests",
    },
}


@pytest.fixture
def address_limit_cache():
    with override_settings(CACHES=TEST_CACHES):
        cache = caches["auth_rate_limit"]
        cache.clear()
        yield
        cache.clear()


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("DADATA_API_KEY", "private-test-key")
    monkeypatch.setenv("DADATA_SEARCH_CITY", "Теплогород")
    requests = []

    def open_request(request, *, timeout):
        payload = json.loads(request.data)
        requests.append(payload)
        suggestion = {
            "value": "г Теплогород, ул Новая, д 7",
            "unrestricted_value": "г Теплогород, ул Новая, д 7",
            "data": {
                "city": "Теплогород",
                "city_district": "Северный",
                "street": "Новая",
                "house": "7",
                "house_fias_id": "house-7",
                "fias_level": "8",
                "geo_lon": "50.6" if payload["count"] == 1 else None,
                "geo_lat": "53.4" if payload["count"] == 1 else None,
                "qc_geo": "0" if payload["count"] == 1 else None,
            },
        }
        return io.BytesIO(json.dumps({"suggestions": [suggestion]}).encode())

    monkeypatch.setattr("catalog.dadata.request.urlopen", open_request)
    return requests


def public_client(ip):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session", REMOTE_ADDR=ip).json()["csrf_token"]
    return client, csrf


def external_search(client, ip):
    return client.get(
        ADDRESS_URL,
        {"q": "Новая 7", "include_external": "1"},
        REMOTE_ADDR=ip,
    )


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=100,
    DADATA_SEARCH_SESSION_LIMIT=1,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_external_search_limit_is_scoped_to_browser_session(
    demo, provider, address_limit_cache
):
    first, _ = public_client("192.0.2.10")
    other_session, _ = public_client("192.0.2.10")

    assert external_search(first, "192.0.2.10").status_code == 200
    blocked = external_search(first, "192.0.2.10")
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "60"
    assert external_search(other_session, "192.0.2.10").status_code == 200
    assert len(provider) == 2


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=1,
    DADATA_SEARCH_SESSION_LIMIT=100,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_external_search_limit_is_scoped_to_real_client_ip(
    demo, provider, address_limit_cache
):
    first, _ = public_client("192.0.2.10")
    other_session, _ = public_client("192.0.2.10")
    other_ip, _ = public_client("192.0.2.11")

    assert external_search(first, "192.0.2.10").status_code == 200
    assert external_search(other_session, "192.0.2.10").status_code == 429
    assert external_search(other_ip, "192.0.2.11").status_code == 200
    assert len(provider) == 2


@pytest.mark.django_db
@override_settings(
    DADATA_RESOLVE_IP_LIMIT=100,
    DADATA_RESOLVE_SESSION_LIMIT=2,
    DADATA_RESOLVE_RATE_WINDOW_SECONDS=600,
)
def test_resolve_limit_preserves_two_idempotent_retries_then_blocks(
    demo, provider, address_limit_cache
):
    client, csrf = public_client("192.0.2.10")
    [suggestion] = external_search(client, "192.0.2.10").json()

    def resolve():
        return client.post(
            RESOLVE_URL,
            {"suggestion": suggestion["suggestion"]},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            REMOTE_ADDR="192.0.2.10",
        )

    first = resolve()
    retry = resolve()
    blocked = resolve()

    assert first.status_code == 200
    assert retry.status_code == 200
    assert retry.json()["id"] == first.json()["id"]
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "600"
    assert Building.objects.count() == 3
    assert len(provider) == 3


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=100,
    DADATA_SEARCH_SESSION_LIMIT=100,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_address_search_fails_closed_when_rate_limit_store_is_unavailable(
    demo, provider, monkeypatch
):
    class UnavailableCacheHandler:
        def __getitem__(self, alias):
            raise RedisConnectionError("cache unavailable")

    monkeypatch.setattr("catalog.address_rate_limit.caches", UnavailableCacheHandler())
    client, _ = public_client("192.0.2.10")

    response = external_search(client, "192.0.2.10")

    assert response.status_code == 503
    assert response.json()["code"] == "ADDRESS_RATE_LIMIT_UNAVAILABLE"
    assert provider == []
