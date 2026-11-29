from uuid import uuid4

import pytest
from django.contrib.auth.models import User
from django.test import Client
from redis.exceptions import ConnectionError as RedisConnectionError

ADMIN_LOGIN = "/admin/login/"
STAFF_LOGIN = "/api/v1/session/login"


@pytest.fixture
def admin_credentials():
    credentials = {"username": f"admin-{uuid4().hex}", "password": "sample-admin-pass"}
    User.objects.create_superuser(**credentials)
    return credentials


def csrf_client():
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    return client, {"HTTP_X_CSRFTOKEN": csrf}


@pytest.mark.django_db
def test_admin_and_staff_api_share_login_limit(admin_credentials, settings):
    settings.LOGIN_RATE_LIMIT = 2
    client, headers = csrf_client()
    wrong = {**admin_credentials, "password": "wrong"}
    assert (
        client.post(
            STAFF_LOGIN, wrong, content_type="application/json", **headers
        ).status_code
        == 401
    )
    assert client.post(ADMIN_LOGIN, wrong, **headers).status_code == 200

    limited = client.post(ADMIN_LOGIN, admin_credentials, **headers)

    assert limited.status_code == 429
    assert limited["Retry-After"] == str(settings.LOGIN_RATE_WINDOW_SECONDS)
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_admin_login_keeps_csrf_and_successful_login_resets_counter(
    admin_credentials, settings
):
    settings.LOGIN_RATE_LIMIT = 2
    client, headers = csrf_client()
    assert client.post(ADMIN_LOGIN, admin_credentials).status_code == 403
    wrong = {**admin_credentials, "password": "wrong"}
    assert client.post(ADMIN_LOGIN, wrong, **headers).status_code == 200
    assert client.post(ADMIN_LOGIN, admin_credentials, **headers).status_code == 302
    assert client.get("/admin/").status_code == 200

    next_client, next_headers = csrf_client()
    assert (
        next_client.post(ADMIN_LOGIN, admin_credentials, **next_headers).status_code
        == 302
    )


@pytest.mark.django_db
def test_admin_login_fails_closed_when_limiter_is_unavailable(
    admin_credentials, monkeypatch
):
    class UnavailableCacheHandler:
        def __getitem__(self, alias):
            raise RedisConnectionError("cache unavailable")

    monkeypatch.setattr("config.login_rate_limit.caches", UnavailableCacheHandler())
    client, headers = csrf_client()

    assert client.post(ADMIN_LOGIN, admin_credentials, **headers).status_code == 503
    assert "_auth_user_id" not in client.session
