import pytest
from django.contrib.auth.models import User
from django.test import Client


@pytest.mark.django_db
def test_admin_publication_persists_revision_and_schedules_repair(demo):
    from events.models import OutboxEvent
    from repairs.models import RepairWork

    client = Client()
    client.force_login(User.objects.create_superuser("registry-admin"))
    data = {
        "service": "HEATING",
        "type": "PLANNED",
        "status": "DRAFT",
        "description": "Работы в доме",
        "source": "Демонстрационный реестр",
        "building_ids": [demo[0].pk],
        "_save": "save",
    }
    response = client.post("/admin/repairs/repairwork/add/", data)
    assert response.status_code == 302
    repair = RepairWork.objects.get()
    assert repair.status == "DRAFT"
    assert repair.revisions.get(version=1).after["building_ids"] == [demo[0].pk]

    data.update(status="ACTIVE", expected_version=repair.version)
    response = client.post(f"/admin/repairs/repairwork/{repair.pk}/change/", data)
    assert response.status_code == 302
    repair.refresh_from_db()
    assert repair.status == "ACTIVE"
    assert repair.activated_at is not None
    assert repair.revisions.get(version=repair.version).before["status"] == "DRAFT"
    assert OutboxEvent.objects.filter(
        type="PROCESS_REPAIR", entity_id=repair.pk, revision=repair.version
    ).exists()
