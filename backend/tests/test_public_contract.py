import sys

import pytest
from django.test import Client


@pytest.mark.django_db
def test_report_requires_csrf_and_a_resident_account():
    client = Client(enforce_csrf_checks=True)
    url = "/api/v1/public/reports"
    response = client.post(url, {}, content_type="application/json")
    assert response.status_code == 403

    prepared = client.get("/api/v1/public/session")
    assert prepared.status_code == 200
    csrf = prepared.json()["csrf_token"]
    response = client.post(
        url, {}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf
    )
    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


@pytest.mark.django_db
def test_report_rejects_oversized_request_before_it_creates_signal(
    demo, resident_client
):
    from reports.models import Report

    client = resident_client(demo[0])
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    body = {
        "building_id": demo[0].pk,
        "description": "Батареи холодные",
        "service": "HEATING",
        "ignored": "x" * 33000,
    }
    response = client.post(
        "/api/v1/public/reports",
        body,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        HTTP_IDEMPOTENCY_KEY="too-large",
    )
    assert response.status_code == 413
    assert response.json()["code"] == "REQUEST_TOO_LARGE"
    assert not Report.objects.exists()


@pytest.mark.django_db
def test_report_rejects_excessive_json_nesting_without_creating_signal(
    demo, resident_client
):
    from reports.models import Report

    client = resident_client(demo[0])
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    depth = sys.getrecursionlimit() + 1
    body = "[" * depth + "null" + "]" * depth
    response = client.post(
        "/api/v1/public/reports",
        body,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf,
        HTTP_IDEMPOTENCY_KEY="invalid-json-depth",
    )

    assert response.status_code == 400
    assert response.json()["code"] == "PARSE_ERROR"
    assert not Report.objects.exists()


@pytest.mark.django_db
def test_confirmation_does_not_reserve_a_key_and_identical_resubmission_reuses_link(
    demo,
    resident_client,
):
    from reports.models import Report

    client = resident_client(demo[0])
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    body = {
        "building_id": demo[0].pk,
        "description": "Нет горячей воды",
        "service": "HEATING",
    }
    headers = {"HTTP_X_CSRFTOKEN": csrf, "HTTP_IDEMPOTENCY_KEY": "repeatable"}
    url = "/api/v1/public/reports"
    first = client.post(url, body, content_type="application/json", **headers)
    assert first.status_code == 400
    assert first.json()["code"] == "SERVICE_CONFIRMATION_REQUIRED"
    assert first.json()["suggested_service"] == "HOT_WATER"
    assert not Report.objects.exists()

    body.update(
        service_choice_confirmed=True,
        confirmation_token=first.json()["confirmation_token"],
    )
    saved = client.post(url, body, content_type="application/json", **headers)
    assert saved.status_code == 201
    body["confirmation_token"] = "stale-token"
    repeated = client.post(url, body, content_type="application/json", **headers)
    assert repeated.status_code == 200
    assert saved.json()["status_url"] == repeated.json()["status_url"]
    assert repeated.json()["service"] == "HEATING"
    body["description"] = "Отопление отключено"
    assert (
        client.post(url, body, content_type="application/json", **headers).status_code
        == 409
    )
    assert Report.objects.count() == 1


@pytest.mark.parametrize(
    "text,expected",
    [
        ("С утра холодные батареи", "HEATING"),
        ("Радиаторы еле тёплые", "HEATING"),
        ("нет отопления", "HEATING"),
        ("нет горячей воды", "HOT_WATER"),
        ("из горячего крана идёт холодная", "HOT_WATER"),
        ("батареи не холодные, проблема с горячей водой", "HOT_WATER"),
        ("нет воды", None),
        ("всё отключили", None),
        ("Нет света в подъезде", "POWER"),
        ("Отключили электричество", "POWER"),
        ("Нет холодной воды", "COLD_WATER"),
        ("Засорилась канализация", "WASTEWATER"),
        ("Нет света и холодной воды", None),
        ("нет отопления и горячей воды", None),
        ("нет горячей и холодной воды", None),
        ("нет холодной и горячей воды", None),
    ],
)
def test_local_classifier_handles_ambiguity_and_negation(text, expected):
    from reports.classifier import classify

    assert classify(text) == expected
