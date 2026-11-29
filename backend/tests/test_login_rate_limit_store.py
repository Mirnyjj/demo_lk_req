import pytest
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError

LOGIN_PATHS = ["/api/v1/session/login", "/api/v1/resident/login"]


@pytest.mark.parametrize("path", LOGIN_PATHS)
@pytest.mark.django_db
def test_login_fails_closed_when_rate_limit_store_is_unavailable(path, monkeypatch):
    class UnavailableCacheHandler:
        def __getitem__(self, alias):
            raise RedisConnectionError("cache unavailable")

    monkeypatch.setattr("config.login_rate_limit.caches", UnavailableCacheHandler())
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    response = client.post(
        path,
        {"username": "unknown-user", "password": "wrong"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )

    assert response.status_code == 503
    assert response.json()["code"] == "LOGIN_RATE_LIMIT_UNAVAILABLE"
