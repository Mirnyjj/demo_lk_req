import json

import pytest


@pytest.mark.parametrize(
    "accept,status", [("application/json", 200), ("text/html", 406)]
)
def test_live_api_negotiates_json_only(client, accept, status):
    response = client.get(
        "/api/v1/health/live", {"callback": "example"}, HTTP_ACCEPT=accept
    )

    assert response.status_code == status
    assert response.headers["Content-Type"].startswith("application/json")
    assert isinstance(response.json(), dict)


@pytest.mark.django_db
def test_report_parser_requires_text_encoding(demo, resident_client):
    from reports.models import Report

    house = demo[0]
    client = resident_client(house)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    description = "Батареи холодные"
    body = json.dumps(
        {"building_id": house.pk, "description": description, "service": "HEATING"},
        ensure_ascii=False,
    ).encode()
    options = {"HTTP_X_CSRFTOKEN": csrf, "HTTP_IDEMPOTENCY_KEY": "report-charset"}
    path = "/api/v1/public/reports"

    unsupported = client.generic(
        "POST", path, body, "application/json; charset=hex", **options
    )
    assert unsupported.status_code == 400
    assert unsupported.json()["code"] == "PARSE_ERROR"
    assert not Report.objects.exists()

    accepted = client.post(path, body, "application/json; charset=utf-8", **options)
    assert accepted.status_code == 201
    assert Report.objects.get().description == description
