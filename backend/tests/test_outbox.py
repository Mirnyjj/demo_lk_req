from datetime import timedelta

import pytest
from django.utils import timezone
from kombu.exceptions import OperationalError


@pytest.mark.django_db
def test_outbox_recovers_after_failed_publish_and_lost_broker_message(
    demo, send_report
):
    from events.delivery import deliver_outbox
    from events.models import OutboxEvent
    from events.reconcile import reconcile
    from reports.models import Report
    from reports.processing import process_report

    send_report(demo[0], "recover")
    event = OutboxEvent.objects.get(type="PROCESS_REPORT")

    def unavailable(_event):
        raise OperationalError("broker unavailable")

    assert deliver_outbox(event_id=event.pk, send=unavailable) == 0
    event.refresh_from_db()
    assert event.state == "PENDING"
    assert Report.objects.get().processed_revision == 0

    # The broker can acknowledge publication before losing the task.
    assert (
        deliver_outbox(
            event_id=event.pk, now=event.next_attempt_at, send=lambda _: None
        )
        == 1
    )
    event.refresh_from_db()
    assert event.state == "SENT"
    recover_at = event.sent_at + timedelta(seconds=31)
    reconcile(now=recover_at)
    event.refresh_from_db()
    assert event.state == "PENDING"

    def consume(entry):
        process_report(entry.entity_id, entry.revision)

    assert deliver_outbox(event_id=event.pk, now=recover_at, send=consume) == 1
    assert Report.objects.get().state == "WAITING_CLUSTER"
    revision = Report.objects.get().processed_revision
    assert revision == 1
    reconcile(now=recover_at + timedelta(minutes=5))
    assert OutboxEvent.objects.filter(type="PROCESS_REPORT").count() == 1
    assert deliver_outbox(event_id=event.pk, send=consume) == 0


@pytest.mark.django_db
def test_late_failure_cannot_override_manual_revision(demo, send_report):
    from events.execution import mark_failure
    from events.models import OutboxEvent
    from reports.models import Report
    from reports.processing import process_report
    from reports.revisions import change_report

    send_report(demo[0], "revision")
    original = Report.objects.get()
    changed = change_report(
        original.pk, original.version, None, service="HOT_WATER", reason="Проверено"
    )
    process_report(changed.pk, changed.processing_revision)
    report = Report.objects.get()
    count = OutboxEvent.objects.count()
    for _ in range(5):
        mark_failure("report", original.pk, original.processing_revision)
    process_report(original.pk, original.processing_revision)
    process_report(report.pk, report.processing_revision)
    assert OutboxEvent.objects.count() == count
    updated = Report.objects.get()
    assert updated.classification_source == "MANUAL"
    assert updated.service == "HOT_WATER"
    assert updated.version == report.version
    assert updated.failed_revision is None


@pytest.mark.django_db
def test_failed_repair_requires_an_explicit_new_version(demo, send_report, client):
    from events.execution import mark_failure
    from events.models import OutboxEvent
    from events.reconcile import reconcile
    from repairs.processing import process_repair
    from repairs.service import reprocess_repair, save_repair
    from reports.models import Report
    from reports.processing import process_report

    draft = save_repair(
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "description": "Работы",
            "source": "Демо",
            "building_ids": [demo[0].pk],
        }
    )
    work = save_repair(
        {"status": "ACTIVE", "version": draft.version}, repair_id=draft.pk
    )
    send_report(demo[0], "coverage")
    moment = timezone.now()
    for attempt in range(5):
        mark_failure(
            "repair",
            work.pk,
            work.version,
            now=moment + timedelta(seconds=attempt * 90),
        )
    reconcile(now=moment + timedelta(minutes=10))
    work.refresh_from_db()
    assert work.processing_attempts == 5
    assert work.processing_failed_version == work.version
    assert (
        OutboxEvent.objects.get(
            entity_id=work.pk, revision=work.version, type="PROCESS_REPAIR"
        ).state
        == "SENT"
    )
    health = client.get("/api/v1/health/ready")
    assert health.status_code == 200
    assert health.json()["repair_processing_failures"] == 1

    new = reprocess_repair(work.pk, work.version, None)
    assert new.version == work.version + 1
    assert client.get("/api/v1/health/ready").json()["repair_processing_failures"] == 0
    revision = new.revisions.get(version=new.version)
    assert revision.before == revision.after
    assert revision.after["building_ids"] == [demo[0].pk]
    process_repair(new.pk, new.version)
    new.refresh_from_db()
    assert new.processed_version == new.version
    report = Report.objects.get()
    process_report(report.pk, report.processing_revision)
    report.refresh_from_db()
    assert report.state == "MATCHED_REPAIR"
    assert report.matched_repair_id == work.pk
