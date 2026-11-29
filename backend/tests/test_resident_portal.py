import pytest
from django.test import Client

REGISTER = "/api/v1/resident/register"
PROFILE = "/api/v1/resident/profile"
REPORTS = "/api/v1/public/reports"


def csrf(client):
    return client.get("/api/v1/public/session").json()["csrf_token"]


def post(client, url, data, token, **headers):
    return client.post(
        url, data, content_type="application/json", HTTP_X_CSRFTOKEN=token, **headers
    )


def registration(house, username):
    return {
        "username": username,
        "full_name": "Иванов Иван Петрович",
        "email": f"{username}@example.com",
        "password": "secret-sample-91",
        "building_id": house.pk,
        "services": ["HEATING"],
        "consent_version": "demo-2026-11-28",
    }


@pytest.mark.django_db
def test_register_select_profile_logout_and_login(demo):
    client = Client(enforce_csrf_checks=True)
    data = registration(demo[0], "resident")
    assert (
        client.post(REGISTER, data, content_type="application/json").status_code == 403
    )
    response = post(client, REGISTER, data, csrf(client))
    assert response.status_code == 201
    profile = response.json()
    assert profile["services"] == ["HEATING"]
    assert profile["available_services"] == ["HEATING", "HOT_WATER"]
    assert profile["address"]["id"] == demo[0].pk
    assert profile["account_number"].isdigit()
    assert client.get(PROFILE).json() == profile

    second = Client(enforce_csrf_checks=True)
    other = post(second, REGISTER, registration(demo[0], "other"), csrf(second)).json()
    assert other["account_number"] != profile["account_number"]
    assert post(client, "/api/v1/resident/logout", {}, csrf(client)).status_code == 204
    assert client.get(PROFILE).status_code == 401
    credentials = {"username": data["username"], "password": data["password"]}
    assert (
        post(client, "/api/v1/resident/login", credentials, csrf(client)).json()
        == profile
    )


@pytest.mark.django_db
def test_profile_allows_only_building_services_and_resets_on_address_change(demo):
    client = Client(enforce_csrf_checks=True)
    details = registration(demo[0], "resident")
    assert (
        post(
            client, REGISTER, {**details, "services": ["POWER"]}, csrf(client)
        ).status_code
        == 400
    )
    assert post(client, REGISTER, details, csrf(client)).status_code == 201

    def patch(data):
        return client.patch(
            PROFILE,
            data,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf(client),
        )

    assert patch({"services": ["HOT_WATER"]}).json()["services"] == ["HOT_WATER"]
    assert patch({"building_id": demo[1].pk, "services": ["POWER"]}).status_code == 400
    assert client.get(PROFILE).json()["address"]["id"] == demo[0].pk
    moved = patch({"building_id": demo[1].pk}).json()
    assert moved["address"]["id"] == demo[1].pk
    assert moved["services"] == []


@pytest.mark.django_db
def test_reports_require_profile_address_and_selected_service_and_hide_other_reports(
    demo,
):
    client = Client(enforce_csrf_checks=True)
    body = {
        "building_id": demo[0].pk,
        "description": "С утра холодные батареи",
        "service": "HEATING",
    }

    def send(visitor, data, key):
        return post(visitor, REPORTS, data, csrf(visitor), HTTP_IDEMPOTENCY_KEY=key)

    assert send(client, body, "anon").status_code == 401
    assert (
        post(client, REGISTER, registration(demo[0], "owner"), csrf(client)).status_code
        == 201
    )
    assert (
        send(client, {**body, "building_id": demo[1].pk}, "address").status_code == 403
    )
    assert send(client, {**body, "service": "HOT_WATER"}, "service").status_code == 403
    assert send(client, {**body, "service": None}, "missing").status_code == 400
    assert (
        client.get(
            f"/api/v1/public/buildings/{demo[1].pk}/status?service=HEATING"
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/public/buildings/{demo[0].pk}/status?service=HEATING"
        ).status_code
        == 200
    )
    saved = send(client, body, "new")
    assert saved.status_code == 201
    status_url = saved.json()["status_url"]
    api_status = REPORTS + status_url.removeprefix("/report") + "/status"
    assert client.get(api_status).status_code == 200
    results = client.get("/api/v1/resident/reports").json()
    assert results["count"] == 1
    assert results["results"][0]["status_url"] == status_url
    assert results["results"][0]["description"] == body["description"]

    other = Client(enforce_csrf_checks=True)
    assert (
        post(other, REGISTER, registration(demo[0], "other"), csrf(other)).status_code
        == 201
    )
    assert other.get(api_status).status_code == 404
    assert other.get("/api/v1/resident/reports").json()["results"] == []
    assert Client().get(api_status).status_code == 404

    assert post(client, "/api/v1/resident/logout", {}, csrf(client)).status_code == 204
    login = {"username": "owner", "password": "secret-sample-91"}
    assert (
        post(client, "/api/v1/resident/login", login, csrf(client)).status_code == 200
    )
    repeated = send(client, body, "new")
    assert repeated.status_code == 200
    assert repeated.json()["status_url"] == status_url
