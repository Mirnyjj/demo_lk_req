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
