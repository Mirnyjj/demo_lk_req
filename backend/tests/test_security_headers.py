import pytest
from django.conf import settings
from django.test import Client


@pytest.mark.django_db
def test_api_responses_are_not_framable(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response["X-Frame-Options"] == "DENY"
    assert response["X-Content-Type-Options"] == "nosniff"


def test_runtime_uses_safe_debug_and_cookie_defaults():
    assert settings.DEBUG is False
    assert settings.SESSION_COOKIE_SECURE is False
    assert settings.CSRF_COOKIE_SECURE is False
