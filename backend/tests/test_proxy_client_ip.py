from ipaddress import ip_network

import pytest
from django.test import Client, override_settings




@pytest.mark.django_db
@override_settings(REPORT_TRUSTED_PROXIES=(ip_network("172.30.0.10/32"),))
def test_login_rate_limit_uses_real_client_ip_from_trusted_proxy():
    client = Client(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    username = f"proxy-{uuid4().hex}"
    credentials = {"username": username, "password": "wrong"}

    for _ in range(5):
        response = client.post(
            "/api/v1/resident/login",
            credentials,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            REMOTE_ADDR="172.30.0.10",
            HTTP_X_REAL_IP="192.0.2.10",
        )
        assert response.status_code == 401

    other_resident = client.post(
        "/api/v1/resident/login",
        credentials,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        REMOTE_ADDR="172.30.0.10",
        HTTP_X_REAL_IP="192.0.2.11",
    )
    assert other_resident.status_code == 401

    blocked_resident = client.post(
        "/api/v1/resident/login",
        credentials,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        REMOTE_ADDR="172.30.0.10",
        HTTP_X_REAL_IP="192.0.2.10",
    )
    assert blocked_resident.status_code == 429
