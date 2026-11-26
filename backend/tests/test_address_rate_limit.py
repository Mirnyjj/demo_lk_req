import pytest
from django.test import Client, override_settings
from redis.exceptions import ConnectionError as RedisConnectionError

ADDRESS_URL = "/api/v1/public/addresses"


def public_client(ip):
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/public/session", REMOTE_ADDR=ip)
    return client


def search(client, ip):
    return client.get(
        ADDRESS_URL, {"q": "Новая 7", "include_external": "1"}, REMOTE_ADDR=ip
    )


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=100,
    DADATA_SEARCH_SESSION_LIMIT=1,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_external_search_limit_is_scoped_to_browser_session(
    demo, dadata_provider, address_rate_limit_cache
):
    first = public_client("192.0.2.10")
    other = public_client("192.0.2.10")
    assert search(first, "192.0.2.10").status_code == 200
    blocked = search(first, "192.0.2.10")
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "60"
    assert search(other, "192.0.2.10").status_code == 200
    assert len(dadata_provider) == 2


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=1,
    DADATA_SEARCH_SESSION_LIMIT=100,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_external_search_limit_is_scoped_to_real_client_ip(
    demo, dadata_provider, address_rate_limit_cache
):
    first = public_client("192.0.2.10")
    other = public_client("192.0.2.10")
    another_ip = public_client("192.0.2.11")
    assert search(first, "192.0.2.10").status_code == 200
    assert search(other, "192.0.2.10").status_code == 429
    assert search(another_ip, "192.0.2.11").status_code == 200
    assert len(dadata_provider) == 2


@pytest.mark.django_db
@override_settings(
    DADATA_SEARCH_IP_LIMIT=100,
    DADATA_SEARCH_SESSION_LIMIT=100,
    DADATA_SEARCH_RATE_WINDOW_SECONDS=60,
)
def test_external_search_fails_closed_when_rate_store_is_unavailable(
    demo, dadata_provider, monkeypatch
):
    class UnavailableCacheHandler:
        def __getitem__(self, alias):
            raise RedisConnectionError("cache unavailable")

    monkeypatch.setattr("catalog.address_rate_limit.caches", UnavailableCacheHandler())
    client = public_client("192.0.2.10")
    response = search(client, "192.0.2.10")
    assert response.status_code == 503
    assert response.json()["code"] == "ADDRESS_RATE_LIMIT_UNAVAILABLE"
    assert dadata_provider == []
