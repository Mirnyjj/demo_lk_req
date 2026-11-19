import hashlib
import logging
from contextlib import contextmanager
from datetime import timedelta
from uuid import UUID

from django.db import connection, transaction
from django.utils import timezone

from dispatch.locking import lock_dispatch
from events.models import OutboxEvent
from events.service import audit, notify
from repairs.models import RepairWork
from reports.models import Report

logger = logging.getLogger("heat.tasks")
RETRY_DELAYS = (1, 5, 15, 60)


@contextmanager
def _execution_lock(entity, entity_id, revision):
    name = f"heat-task:{entity}:{entity_id}:{revision}".encode()
    key = int.from_bytes(
        hashlib.blake2b(name, digest_size=8).digest(), "big", signed=True
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [key])
        locked = cursor.fetchone()[0]
    try:
        yield locked
    finally:
        if locked:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [key])


def _event(kind, entity_id, rev):
    return OutboxEvent.objects.filter(entity_id=entity_id, revision=rev, type=kind)


@transaction.atomic
def mark_failure(entity, entity_id, revision, *, now=None):
    lock_dispatch()
    now = now or timezone.now()
    is_report = entity == "report"
    model, kind = (
        (Report, OutboxEvent.Type.PROCESS_REPORT)
        if is_report
        else (RepairWork, OutboxEvent.Type.PROCESS_REPAIR)
    )
    item = model.objects.select_for_update().filter(pk=entity_id).first()
    if item is None:
        return
    current, processed, failed = (
        (item.processing_revision, item.processed_revision, item.failed_revision)
        if is_report
        else (item.version, item.processed_version, item.processing_failed_version)
    )
    if (
        revision != current
        or processed >= revision
        or failed == revision
        or (is_report and item.cluster_excluded_reason)
    ):
        return
    item.processing_attempts += 1
    final = item.processing_attempts > len(RETRY_DELAYS)
    if final:
        _event(kind, entity_id, revision).update(
            state=OutboxEvent.State.SENT,
            sent_at=now,
            lease_owner=None,
            lease_until=None,
        )
        if is_report:
            item.failed_revision = revision
            item.state = Report.State.PROCESSING_FAILED
            item.processing_reason = "PROCESSING_FAILED"
            item.version += 1
            item.updated_at = now
        else:
            item.processing_failed_version = revision
        audit("PROCESSING_FAILED", entity, item, after={"revision": revision}, now=now)
        notify(entity if is_report else "repair_processing", item, now)
    else:
        _event(kind, entity_id, revision).update(
            state=OutboxEvent.State.PENDING,
            lease_owner=None,
            lease_until=None,
            next_attempt_at=now
            + timedelta(seconds=RETRY_DELAYS[item.processing_attempts - 1]),
        )
    item.save()


def run_processing(entity, entity_id, revision, process, task_id):
    entity_id = UUID(str(entity_id))
    kind = (
        OutboxEvent.Type.PROCESS_REPORT
        if entity == "report"
        else OutboxEvent.Type.PROCESS_REPAIR
    )
    with _execution_lock(entity, entity_id, revision) as locked:
        if (
            not locked
            or _event(kind, entity_id, revision)
            .filter(next_attempt_at__gt=timezone.now())
            .exists()
        ):
            return
        started = timezone.now()
        try:
            process(entity_id, revision)
        except Exception:
            logger.exception("task_id=%s entity=%s status=failed", task_id, entity)
            mark_failure(entity, entity_id, revision)
        else:
            elapsed = (timezone.now() - started).total_seconds()
            logger.info(
                "task_id=%s entity=%s status=ok duration_seconds=%.3f",
                task_id,
                entity,
                elapsed,
            )
