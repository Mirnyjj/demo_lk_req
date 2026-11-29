import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from test_resident_portal import REGISTER, csrf, post, registration

from residents.models import ResidentProfile

VERSION = "demo-2026-11-28"


@pytest.mark.django_db
@pytest.mark.parametrize("version", [None, "", "demo-old"])
def test_registration_rejects_missing_or_outdated_consent(demo, version):
    client = Client(enforce_csrf_checks=True)
    data = registration(demo[0], "without-consent")
    data.pop("consent_version", None)
    if version is not None:
        data["consent_version"] = version

    response = post(client, REGISTER, data, csrf(client))

    assert response.status_code == 400
    assert not get_user_model().objects.filter(username=data["username"]).exists()
    assert not ResidentProfile.objects.exists()


@pytest.mark.django_db
def test_registration_records_consent_with_profile(demo):
    client = Client(enforce_csrf_checks=True)
    data = registration(demo[0], "with-consent")

    response = post(
        client, REGISTER, {**data, "consent_version": VERSION}, csrf(client)
    )

    assert response.status_code == 201
    profile = ResidentProfile.objects.get(user__username=data["username"])
    assert profile.consent_version == VERSION
    assert profile.consented_at is not None
