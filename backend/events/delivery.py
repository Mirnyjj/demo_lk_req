import logging
import uuid
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from config.celery import app
from dispatch.consumer import DISPATCH_GROUP

from .models import OutboxEvent

logger = logging.getLogger("heat.outbox")
BATCH_SIZE = 50


@transaction.atomic
def _lease(owner, now, cutoff, event_id):
    available = Q(state=OutboxEvent.State.PENDING) | Q(
        state=OutboxEvent.State.LEASED, lease_until__lte=now
    )
    pending = OutboxEvent.objects.filter(available, next_attempt_at__lte=cutoff)
    if event_id:
        pending = pending.filter(pk=event_id)
    entries = list(
        pending.select_for_update(skip_locked=True).order_by("next_attempt_at", "pk")[
            :BATCH_SIZE
        ]
    )
    for event in entries:
        event.state = OutboxEvent.State.LEASED
        event.lease_owner = owner
        event.lease_until = now + timedelta(seconds=30)
        event.attempts += 1
    OutboxEvent.objects.bulk_update(
        entries, ["state", "lease_owner", "lease_until", "attempts"]
    )
    return entries


def _send(event):
    if event.type == OutboxEvent.Type.ENTITY_CHANGED:
        payload = {
            "event_id": str(event.pk),
            "entity_type": event.entity_type,
            "entity_id": str(event.entity_id),
            "version": event.revision,
            "occurred_at": event.occurred_at.isoformat(),
        }
        async_to_sync(get_channel_layer().group_send)(
            DISPATCH_GROUP, {"type": "entity.changed", "payload": payload}
        )
        return

    name = {
        OutboxEvent.Type.PROCESS_REPORT: "reports.process",
        OutboxEvent.Type.PROCESS_REPAIR: "repairs.process",
    }[event.type]
    app.send_task(name, args=[str(event.entity_id), event.revision], retry=False)


def _publish(entries, owner, send):
    delivered = 0
    for event in entries:
        leased = OutboxEvent.objects.filter(pk=event.pk, lease_owner=owner)
        try:
            send(event)
        except Exception:
            logger.warning(
                "outbox_publish_failed event_id=%s attempt=%s",
                event.pk,
                event.attempts,
                exc_info=True,
            )
            seconds = min(2 ** min(event.attempts - 1, 6), 60)
            leased.update(
                state=OutboxEvent.State.PENDING,
                lease_owner=None,
                lease_until=None,
                next_attempt_at=timezone.now() + timedelta(seconds=seconds),
            )
        else:
            delivered += leased.update(
                state=OutboxEvent.State.SENT,
                lease_owner=None,
                lease_until=None,
                sent_at=timezone.now(),
            )
    return delivered


def deliver_outbox(*, event_id=None, now=None, send=_send, drain=False):
    cutoff = now or timezone.now()
    owner = uuid.uuid4()
    delivered = 0
    while True:
        entries = _lease(owner, now or timezone.now(), cutoff, event_id)
        delivered += _publish(entries, owner, send)
        if not drain or len(entries) < BATCH_SIZE:
            return delivered
