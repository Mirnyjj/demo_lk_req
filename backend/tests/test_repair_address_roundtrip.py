import pytest
from django.contrib.auth.models import Group, User
from django.test import Client
from django.urls import reverse


def assert_covered_house(repair, house):
    assert repair["building_ids"] == [house.pk]
    assert [building["id"] for building in repair["buildings"]] == [house.pk]
    assert repair["buildings"][0]["services"] == ["HEATING", "HOT_WATER"]


@pytest.mark.django_db
def test_repair_keeps_its_address_until_replaced_through_dispatch_api(demo):
    first, second = demo
    dispatcher = User.objects.create_user("repair-dispatcher")
    dispatcher.groups.add(Group.objects.create(name="dispatchers"))
    client = Client(enforce_csrf_checks=True)
    client.force_login(dispatcher)
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    json_request = {"content_type": "application/json", "HTTP_X_CSRFTOKEN": csrf}
    list_url = reverse("dispatch-repairs")
    created = client.post(
        list_url,
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "description": "Устранение утечки",
            "source": "Оперативная сводка",
            "building_ids": [first.pk],
        },
        **json_request,
    )
    assert created.status_code == 201
    draft = created.json()
    assert draft["status"] == "DRAFT"
    assert_covered_house(draft, first)

    detail_url = reverse("dispatch-repair", kwargs={"repair_id": draft["id"]})
    listed = client.get(list_url)
    assert listed.status_code == 200
    [listed_draft] = listed.json()["results"]
    assert listed_draft["id"] == draft["id"]
    assert_covered_house(listed_draft, first)
    detail = client.get(detail_url)
    assert detail.status_code == 200
    assert_covered_house(detail.json(), first)

    activated = client.patch(
        detail_url, {"status": "ACTIVE", "version": draft["version"]}, **json_request
    )
    assert activated.status_code == 200
    active = activated.json()
    assert active["status"] == "ACTIVE"
    assert_covered_house(active, first)
    assert_covered_house(client.get(detail_url).json(), first)

    replaced = client.patch(
        detail_url,
        {"version": active["version"], "building_ids": [second.pk]},
        **json_request,
    )
    assert replaced.status_code == 200
    updated = replaced.json()
    assert_covered_house(updated, second)

    rejected = client.patch(
        detail_url,
        {"version": updated["version"], "building_ids": []},
        **json_request,
    )
    assert rejected.status_code == 400
    assert rejected.json()["code"] == "INVALID_COVERAGE"
    saved = client.get(detail_url).json()
    assert saved["status"] == "ACTIVE"
    assert saved["version"] == updated["version"]
    assert_covered_house(saved, second)
