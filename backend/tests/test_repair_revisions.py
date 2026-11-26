import pytest
from acceptance_support import active_work, process_all
from django.urls import reverse


@pytest.mark.django_db
def test_last_repair_revision_reprocesses_intermediate_coverage_only_once(
    demo, send_report
):
    from catalog.models import Building, BuildingService
    from events.models import OutboxEvent
    from repairs.processing import process_repair
    from repairs.service import save_repair
    from reports.models import Report
    from reports.processing import process_report

    first, second = demo
    third = Building.objects.create(
        district=first.district,
        street=first.street,
        number="3",
        longitude=50.5,
        latitude=53.5,
    )
    BuildingService.objects.create(building=third, service="HEATING")
    client = None
    for number, building in enumerate((first, second, third)):
        client, _ = send_report(building, str(number), client)
    for report in Report.objects.all():
        process_report(report.pk, report.processing_revision)

    draft = save_repair(
        {
            "service": "HEATING",
            "type": "PLANNED",
            "description": "Перенос покрытия",
            "source": "Демо",
            "building_ids": [first.pk],
        }
    )
    work = save_repair(
        {"status": "ACTIVE", "version": draft.version}, repair_id=draft.pk
    )
    mid = save_repair(
        {"version": work.version, "building_ids": [second.pk]}, repair_id=work.pk
    )
    last = save_repair(
        {"version": mid.version, "building_ids": [third.pk]}, repair_id=work.pk
    )
    process_repair(work.pk, work.version)
    assert set(Report.objects.values_list("processing_revision", flat=True)) == {1}
    process_repair(last.pk, last.version)
    assert set(Report.objects.values_list("processing_revision", flat=True)) == {2}
    assert last.revisions.filter(enqueued_at__isnull=False).count() == 4
    count = OutboxEvent.objects.count()
    process_repair(last.pk, last.version)
    assert OutboxEvent.objects.count() == count
    assert set(Report.objects.values_list("processing_revision", flat=True)) == {2}


@pytest.mark.django_db
def test_repair_completion_uses_service_of_active_revision(demo, send_report):
    from repairs.processing import process_repair
    from repairs.service import save_repair
    from reports.models import Report

    house = demo[0]
    work = active_work([house])
    resident, status_url = send_report(house, "before-completion")
    first = Report.objects.get()
    send_report(house, "after-completion")
    second = Report.objects.exclude(pk=first.pk).get()

    work = save_repair(
        {
            "version": work.version,
            "status": "COMPLETED",
            "service": "HOT_WATER",
            "actual_completed_at": first.received_at,
        },
        repair_id=work.pk,
    )
    process_repair(work.pk, work.version)
    process_all()

    first.refresh_from_db()
    assert first.state == Report.State.REPAIR_COMPLETED
    assert first.completed_repair_id == work.pk
    assert first.repair_links.get().end_reason == "REPAIR_COMPLETED"

    second.refresh_from_db()
    assert second.state == Report.State.WAITING_CLUSTER
    assert second.completed_repair_id is None
    assert second.repair_links.get().end_reason == "RECEIVED_AFTER_COMPLETION"

    status = resident.get(
        reverse("report-status", kwargs={"token": status_url.split("/")[-1]})
    )
    assert status.status_code == 200
    assert status.json()["completed_work"]["service"] == "HEATING"
