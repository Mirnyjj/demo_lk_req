import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from uuid import UUID

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import AuditEvent, OutboxEvent, QueueHeartbeat

logger = logging.getLogger("heat.outbox")
_delivery_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="outbox")
_delivery_active = Lock()
_http_delivery = ContextVar("heat_http_delivery", default=False)


@contextmanager
def fast_http_delivery():
    token = _http_delivery.set(True)
    try:
        yield
    finally:
        _http_delivery.reset(token)


def _after_commit():
    from .delivery import deliver_outbox

    close_old_connections()
    try:
        deliver_outbox()
    except Exception:
        logger.exception("outbox_delivery_failed")
    finally:
        close_old_connections()
        _delivery_active.release()


def _schedule_delivery():
    if _delivery_active.acquire(blocking=False):
        try:
            _delivery_pool.submit(_after_commit)
        except RuntimeError:
            _delivery_active.release()
            raise


def enqueue(kind, entity_type, entity_id, revision, now=None):
    now = now or timezone.now()
    event, created = OutboxEvent.objects.get_or_create(
        event_key=f"{kind}:{entity_type}:{entity_id}:{revision}",
        defaults={
            "type": kind,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "revision": revision,
            "occurred_at": now,
            "next_attempt_at": now,
        },
    )
    if created and settings.OUTBOX_FAST_DELIVERY and _http_delivery.get():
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
    AuditEvent.objects.create(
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
