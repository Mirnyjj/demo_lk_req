from ipaddress import ip_network
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.test import Client, override_settings

from config.client_ip import client_ip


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


def test_untrusted_peer_cannot_spoof_real_ip_header():
    request = SimpleNamespace(
        META={
            "REMOTE_ADDR": "198.51.100.10",
            "HTTP_X_REAL_IP": "203.0.113.20",
        }
    )
    assert client_ip(request) == "198.51.100.10"


@pytest.mark.django_db
@override_settings(
    REPORT_IP_LIMIT=1,
    REPORT_TRUSTED_PROXIES=(ip_network("172.30.0.10/32"),),
)
def test_report_ip_limit_distinguishes_residents_behind_same_proxy(
    demo, resident_client
):
    def submit(real_ip, key):
        client = resident_client(demo[0])
        csrf = client.get("/api/v1/public/session").json()["csrf_token"]
        return client.post(
            "/api/v1/public/reports",
            {
                "building_id": demo[0].pk,
                "description": "Батареи холодные",
                "service": "HEATING",
            },
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_IDEMPOTENCY_KEY=key,
            REMOTE_ADDR="172.30.0.10",
            HTTP_X_REAL_IP=real_ip,
        )

    assert submit("192.0.2.10", "proxy-report-1").status_code == 201
    assert submit("192.0.2.11", "proxy-report-2").status_code == 201
    assert submit("192.0.2.10", "proxy-report-3").status_code == 429
