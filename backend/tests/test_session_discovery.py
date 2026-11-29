import pytest
from django.contrib.auth.models import Group, User


@pytest.mark.django_db
def test_resident_has_only_a_resident_session(demo, resident_client):
    client = resident_client(demo[0])
    probe = client.get("/api/v1/resident/session")
    assert probe.status_code == 200
    assert probe.json() == client.get("/api/v1/resident/profile").json()
    assert probe["Cache-Control"] == "no-store"
    assert client.get("/api/v1/session/me").status_code == 204
    assert client.get("/api/v1/dispatch/incidents").status_code == 403


@pytest.mark.django_db
def test_dispatch_probe_stops_identifying_user_after_role_revocation(client):
    group = Group.objects.create(name="dispatchers")
    user = User.objects.create_user("dispatcher-session")
    user.groups.add(group)
    client.force_login(user)

    probe = client.get("/api/v1/session/me")
    assert probe.status_code == 200
    assert probe.json()["id"] == user.pk
    assert probe.json()["role"] == "DISPATCHER"
    assert probe["Cache-Control"] == "no-store"
    assert client.get("/api/v1/resident/session").status_code == 204

    user.groups.remove(group)

    no_session = client.get("/api/v1/session/me")
    assert no_session.status_code == 204
    assert not no_session.content
    assert no_session["Cache-Control"] == "no-store"
    assert client.get("/api/v1/dispatch/incidents").status_code == 403
