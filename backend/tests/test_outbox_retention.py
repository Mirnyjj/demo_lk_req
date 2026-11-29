from datetime import timedelta
from uuid import uuid4

import pytest
from acceptance_support import make_incident
from django.utils import timezone

from dispatch.actions import apply_action
from events import reconcile
from events.models import OutboxEvent, OutboxEventKey
from events.service import enqueue
from events.tasks import purge_outbox
from reports.models import Report
from reports.revisions import change_report


@pytest.mark.django_db
def test_outbox_retention_purges_only_old_sent_events_and_keeps_dedupe_keys(
    settings,
):
    settings.OUTBOX_RETENTION_DAYS = 30
    now = timezone.now()
    old_id, fresh_id, pending_id, leased_id = [uuid4() for _ in range(4)]
    old = enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", old_id, 1, now)
    fresh = enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", fresh_id, 1, now)
    pending = enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", pending_id, 1, now)
    leased = enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", leased_id, 1, now)

    OutboxEvent.objects.filter(pk=old.pk).update(
        state=OutboxEvent.State.SENT, sent_at=now - timedelta(days=31)
    )
    OutboxEvent.objects.filter(pk=fresh.pk).update(
        state=OutboxEvent.State.SENT, sent_at=now - timedelta(days=29)
    )
    OutboxEvent.objects.filter(pk=leased.pk).update(
        state=OutboxEvent.State.LEASED, sent_at=now - timedelta(days=31)
    )

    assert purge_outbox(now=now) == 1
    assert not OutboxEvent.objects.filter(pk=old.pk).exists()
    assert OutboxEvent.objects.filter(pk=fresh.pk, state="SENT").exists()
    assert OutboxEvent.objects.filter(pk=pending.pk, state="PENDING").exists()
    assert OutboxEvent.objects.filter(pk=leased.pk, state="LEASED").exists()
    assert OutboxEventKey.objects.filter(
        event_key=f"{old.type}:report:{old_id}:1"
    ).exists()

    assert enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", old_id, 1, now) is None
    assert not OutboxEvent.objects.filter(event_key=old.event_key).exists()


@pytest.mark.django_db
def test_retention_keeps_sent_report_event_until_revision_is_terminal(
    demo, send_report, settings
):
    settings.OUTBOX_FAST_DELIVERY = False
    send_report(demo[0], "outbox-retention-report")
    report = Report.objects.get()
    event = OutboxEvent.objects.get(type=OutboxEvent.Type.PROCESS_REPORT)
    now = timezone.now()
    OutboxEvent.objects.filter(pk=event.pk).update(
        state=OutboxEvent.State.SENT, sent_at=now - timedelta(days=31)
    )

    assert purge_outbox(now=now) == 0
    assert OutboxEvent.objects.filter(pk=event.pk).exists()
    assert report.processed_revision == 0

    Report.objects.filter(pk=report.pk).update(
        processed_revision=report.processing_revision
    )
    assert purge_outbox(now=now) == 1
    assert not OutboxEvent.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_retention_purges_sent_revision_cancelled_by_incident_resolution(
    demo, send_report, settings, monkeypatch
):
    settings.OUTBOX_RETENTION_DAYS = 30
    incident = make_incident(demo, send_report)
    report = Report.objects.order_by("received_at").first()
    requested = change_report(report.pk, report.version, None)
    event = OutboxEvent.objects.get(
        entity_id=requested.pk,
        revision=requested.processing_revision,
        type=OutboxEvent.Type.PROCESS_REPORT,
    )
    now = timezone.now()
    OutboxEvent.objects.filter(pk=event.pk).update(
        state=OutboxEvent.State.SENT, sent_at=now - timedelta(days=31)
    )
    assert purge_outbox(now=now) == 0

    def resolve_before_enqueue(*args):
        apply_action(
            incident.pk,
            "resolve",
            {"version": incident.version, "reason": "Обработка завершена"},
            None,
        )
        assert purge_outbox(now=now) == 1
        return enqueue(*args)

    monkeypatch.setattr(reconcile, "enqueue", resolve_before_enqueue)
    reconcile.reconcile(now=now)
    assert not OutboxEvent.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_retention_keeps_sent_repair_event_until_revision_is_terminal(demo, settings):
    from repairs.service import save_repair

    settings.OUTBOX_FAST_DELIVERY = False
    repair = save_repair(
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "description": "Работы",
            "source": "Демо",
            "building_ids": [demo[0].pk],
        }
    )
    event = OutboxEvent.objects.get(
        type=OutboxEvent.Type.PROCESS_REPAIR, entity_id=repair.pk
    )
    now = timezone.now()
    OutboxEvent.objects.filter(pk=event.pk).update(
        state=OutboxEvent.State.SENT, sent_at=now - timedelta(days=31)
    )

    assert purge_outbox(now=now) == 0
    assert OutboxEvent.objects.filter(pk=event.pk).exists()
    assert repair.processed_version == 0

    from repairs.models import RepairWork

    RepairWork.objects.filter(pk=repair.pk).update(processed_version=repair.version)
    assert purge_outbox(now=now) == 1
    assert not OutboxEvent.objects.filter(pk=event.pk).exists()
