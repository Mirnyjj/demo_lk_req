import pytest
from django.test import Client, override_settings

from catalog.models import Building

ADDRESS_URL = "/api/v1/public/addresses"
RESOLVE_URL = f"{ADDRESS_URL}/resolve"


@pytest.mark.django_db
@override_settings(
    DADATA_RATE_LIMITS={"search": (30, 20, 60), "resolve": (100, 2, 600)}
)
def test_resolve_limit_preserves_retries_then_blocks(
    demo, dadata_provider, address_rate_limit_cache
):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    [suggestion] = client.get(
        ADDRESS_URL, {"q": "Новая 7", "include_external": "1"}
    ).json()

    def resolve():
        return client.post(
            RESOLVE_URL,
            {"suggestion": suggestion["suggestion"]},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )

    first, retry, blocked = resolve(), resolve(), resolve()
    assert first.status_code == retry.status_code == 200
    assert retry.json()["id"] == first.json()["id"]
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "600"
    assert Building.objects.count() == 3
    assert len(dadata_provider) == 3


@pytest.mark.django_db
@override_settings(
    DADATA_RATE_LIMITS={
        "search": (30, 20, 60),
        "resolve": (1, 100, 600),
    }
)
def test_resolve_limit_is_scoped_to_real_client_ip(
    demo, dadata_provider, address_rate_limit_cache
):
    first = Client(enforce_csrf_checks=True)
    same_ip = Client(enforce_csrf_checks=True)
    other_ip = Client(enforce_csrf_checks=True)
    csrf = first.get("/api/v1/public/session").json()["csrf_token"]
    same_csrf = same_ip.get("/api/v1/public/session").json()["csrf_token"]
    other_csrf = other_ip.get("/api/v1/public/session").json()["csrf_token"]
    [suggestion] = first.get(
        ADDRESS_URL,
        {"q": "Новая 7", "include_external": "1"},
        REMOTE_ADDR="192.0.2.10",
    ).json()

    def resolve(client, token, ip):
        return client.post(
            RESOLVE_URL,
            {"suggestion": suggestion["suggestion"]},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
            REMOTE_ADDR=ip,
        )

    assert resolve(first, csrf, "192.0.2.10").status_code == 200
    assert resolve(same_ip, same_csrf, "192.0.2.10").status_code == 429
    assert resolve(other_ip, other_csrf, "192.0.2.11").status_code == 200
    assert Building.objects.count() == 3
    assert len(dadata_provider) == 3
