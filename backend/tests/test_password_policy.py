from uuid import uuid4

import pytest
from django.test import Client


@pytest.mark.parametrize("password", ["password", "12345678"])
@pytest.mark.django_db
def test_resident_registration_rejects_common_and_numeric_passwords(demo, password):
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"weak-{uuid4().hex}"
    response = client.post(
        "/api/v1/resident/register",
        {
            "username": username,
            "full_name": "Иванов Иван Петрович",
            "email": f"{username}@example.com",
            "password": password,
            "building_id": demo[0].pk,
            "services": ["HEATING"],
            "consent_version": "demo-2026-11-28",
        },
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 400
    assert "password" in response.json()["fields"]
