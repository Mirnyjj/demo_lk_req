import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import UUID

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import AuditEvent, OutboxEvent, OutboxEventKey, QueueHeartbeat

logger = logging.getLogger("heat.outbox")
_delivery_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="outbox")
_delivery_lock = Lock()
_delivery_active = False
_delivery_requested = False


def _deliver_ready():
    from .delivery import deliver_outbox

    close_old_connections()
    try:
        deliver_outbox(drain=True)
    finally:
        close_old_connections()


def _after_commit():
    global _delivery_active, _delivery_requested
    while True:
        with _delivery_lock:
            if not _delivery_requested:
                _delivery_active = False
                return
            _delivery_requested = False
        try:
            _deliver_ready()
        except Exception:
            logger.exception("outbox_delivery_failed")


def _schedule_delivery():
    global _delivery_active, _delivery_requested
    with _delivery_lock:
        _delivery_requested = True
        if _delivery_active:
            return
        _delivery_active = True
        try:
            _delivery_pool.submit(_after_commit)
        except RuntimeError:
            _delivery_active = False
            raise


def wait_for_delivery():
    _delivery_pool.submit(lambda: None).result()


@transaction.atomic
def enqueue(kind, entity_type, entity_id, revision, now=None):
    now = now or timezone.now()
    event_key = f"{kind}:{entity_type}:{entity_id}:{revision}"
    _, created = OutboxEventKey.objects.get_or_create(
        event_key=event_key, defaults={"created_at": now}
    )
    if not created:
        event = OutboxEvent.objects.filter(event_key=event_key).first()
        return event

    event = OutboxEvent.objects.create(
        event_key=event_key,
        type=kind,
        entity_type=entity_type,
        entity_id=entity_id,
        revision=revision,
        occurred_at=now,
        next_attempt_at=now,
    )
    if settings.OUTBOX_FAST_DELIVERY:
        transaction.on_commit(_schedule_delivery, robust=True)
    return event


def notify(entity_type, entity, now=None):
    return enqueue(
        OutboxEvent.Type.ENTITY_CHANGED, entity_type, entity.pk, entity.version, now
    )


def audit(
    action,
    entity_type,
    entity,
    *,
    actor=None,
    before=None,
    after=None,
    reason="",
    now=None,
):
    entity_id = UUID(int=entity.pk) if isinstance(entity.pk, int) else entity.pk
    return AuditEvent.objects.create(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor=actor,
        before=before or {},
        after=after or {},
        reason=reason,
        occurred_at=now or timezone.now(),
    )


def heartbeat(name, now=None):
    QueueHeartbeat.objects.update_or_create(
        name=name, defaults={"last_seen_at": now or timezone.now()}
    )
