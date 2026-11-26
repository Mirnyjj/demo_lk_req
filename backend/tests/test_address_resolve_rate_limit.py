import pytest
from django.test import Client, override_settings

from catalog.models import Building

ADDRESS_URL = "/api/v1/public/addresses"
RESOLVE_URL = f"{ADDRESS_URL}/resolve"


@pytest.mark.django_db
@override_settings(
    DADATA_RESOLVE_IP_LIMIT=100,
    DADATA_RESOLVE_SESSION_LIMIT=2,
    DADATA_RESOLVE_RATE_WINDOW_SECONDS=600,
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
