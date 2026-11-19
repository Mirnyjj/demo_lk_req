import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from test_resident_portal import REGISTER, csrf, post, registration

from reports.models import Report, ReporterSession
from reports.submission import submit_report
from reports.tokens import REPORTER_COOKIE, reporter_token, status_token


@pytest.mark.django_db
def test_registration_validates_username_length_after_normalization(demo):
    client = Client(enforce_csrf_checks=True)
    payload = registration(demo[0], "resident")
    response = post(client, REGISTER, {**payload, "username": "ß" * 76}, csrf(client))
    assert response.status_code == 400
    assert not get_user_model().objects.exists()


@pytest.mark.django_db
def test_duplicate_email_or_username_cannot_create_partial_accounts(demo):
    first = Client(enforce_csrf_checks=True)
    payload = registration(demo[0], "resident")
    assert post(first, REGISTER, payload, csrf(first)).status_code == 201
    visitor = Client(enforce_csrf_checks=True)
    token = csrf(visitor)
    duplicates = [
        {**payload, "username": "RESIDENT", "email": "new@example.com"},
        {**payload, "username": "other", "email": payload["email"].upper()},
    ]
    for duplicate in duplicates:
        assert post(visitor, REGISTER, duplicate, token).status_code == 409
    assert get_user_model().objects.count() == 1
    assert ReporterSession.objects.count() == 1


@pytest.mark.django_db
def test_existing_anonymous_report_requires_originating_cookie(demo):
    session = ReporterSession.objects.create()
    report, _ = submit_report(
        session.pk,
        "legacy",
        {"building_id": demo[0].pk, "description": "С утра холодные батареи"},
        "127.0.0.1",
    )
    assert report.owner_id is None
    url = f"/api/v1/public/reports/{status_token(report)}/status"
    visitor = Client()
    assert visitor.get(url).status_code == 404
    visitor.cookies[REPORTER_COOKIE] = reporter_token(session.pk)
    assert visitor.get(url).status_code == 200
    assert Report.objects.count() == 1
