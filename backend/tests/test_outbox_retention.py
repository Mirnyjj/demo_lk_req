from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone


@pytest.mark.django_db
def test_outbox_retention_purges_only_old_sent_events_and_keeps_dedupe_keys(
    demo, settings
):
    from events.models import OutboxEvent, OutboxEventKey
    from events.service import enqueue
    from events.tasks import purge_outbox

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
