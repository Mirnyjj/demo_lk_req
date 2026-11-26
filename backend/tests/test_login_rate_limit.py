from uuid import uuid4

import pytest
from django.test import Client


@pytest.mark.parametrize(
    "path",
    ["/api/v1/session/login", "/api/v1/resident/login"],
)
@pytest.mark.django_db
def test_login_rejects_sixth_failed_attempt_from_same_source(path):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"unknown-{uuid4().hex}"
    credentials = {"username": username, "password": "not-the-password"}

    for _ in range(5):
        response = client.post(
            path,
            credentials,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 401

    blocked = client.post(
        path,
        credentials,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert blocked.status_code == 429


@pytest.mark.django_db
def test_login_rate_limit_normalizes_username_case():
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"unknown-{uuid4().hex}"

    for _ in range(5):
        response = client.post(
            "/api/v1/resident/login",
            {"username": username.upper(), "password": "wrong"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/v1/resident/login",
        {"username": username, "password": "wrong"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert blocked.status_code == 429


@pytest.mark.django_db
def test_login_rate_limit_is_scoped_to_source_and_username():
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"unknown-{uuid4().hex}"
    credentials = {"username": username, "password": "wrong"}

    for _ in range(5):
        response = client.post(
            "/api/v1/session/login",
            credentials,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            REMOTE_ADDR="192.0.2.10",
        )
        assert response.status_code == 401

    other_user = client.post(
        "/api/v1/session/login",
        {"username": f"other-{uuid4().hex}", "password": "wrong"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        REMOTE_ADDR="192.0.2.10",
    )
    other_source = client.post(
        "/api/v1/session/login",
        credentials,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        REMOTE_ADDR="192.0.2.11",
    )
    assert other_user.status_code == 401
    assert other_source.status_code == 401


@pytest.mark.django_db
def test_successful_login_resets_failed_attempts():
    from django.contrib.auth import get_user_model

    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"staff-{uuid4().hex}"
    password = "correct-login-password"
    get_user_model().objects.create_superuser(username=username, password=password)

    for _ in range(4):
        response = client.post(
            "/api/v1/session/login",
            {"username": username, "password": "wrong"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 401

    signed_in = client.post(
        "/api/v1/session/login",
        {"username": username, "password": password},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert signed_in.status_code == 200
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]

    for _ in range(5):
        response = client.post(
            "/api/v1/session/login",
            {"username": username, "password": "wrong"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/v1/session/login",
        {"username": username, "password": "wrong"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert blocked.status_code == 429
    assert blocked.headers.get("Retry-After") == "900"
