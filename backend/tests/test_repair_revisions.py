import pytest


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
    BuildingService.objects.create(
        building=third, zone=first.services.first().zone, service="HEATING"
    )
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
