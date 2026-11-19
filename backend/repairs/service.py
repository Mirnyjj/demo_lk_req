from django.db import transaction
from django.http import Http404
from django.utils import timezone

from config.api import check_version
from config.errors import ApiFailure
from dispatch.locking import lock_dispatch
from events.models import OutboxEvent
from events.service import audit, enqueue, notify

from .models import RepairRevision, RepairWork
from .validation import EDITABLE_FIELDS, TRANSITIONS, validate_repair


def snapshot(work, building_ids):
    return {
        "status": work.status,
        "service": work.service,
        "building_ids": sorted(building_ids),
        **{
            field: value.isoformat() if value else None
            for field in ("planned_start", "eta", "actual_completed_at", "activated_at")
            for value in [getattr(work, field)]
        },
    }


def _new_revision(work, before, after, actor, action, now):
    RepairRevision.objects.create(
        repair=work, version=work.version, before=before, after=after, occurred_at=now
    )
    audit(action, "repair", work, actor=actor, before=before, after=after, now=now)
    enqueue(OutboxEvent.Type.PROCESS_REPAIR, "repair", work.pk, work.version, now)
    notify("repair", work, now)


def _get_locked(repair_id):
    work = RepairWork.objects.select_for_update().filter(pk=repair_id).first()
    if work is None:
        raise Http404
    return work


@transaction.atomic
def save_repair(data, *, repair_id=None, initial_id=None, actor=None, now=None):
    lock_dispatch()
    now = now or timezone.now()
    if repair_id is None:
        if data.get("status", "DRAFT") != "DRAFT":
            raise ApiFailure(
                "DRAFT_REQUIRED", message="Создайте черновик перед публикацией работы."
            )
        work = RepairWork(created_at=now, updated_at=now)
        if initial_id is not None:
            work.pk = initial_id
        before, old_buildings = {}, []
    else:
        work = _get_locked(repair_id)
        check_version(work, data.get("version"))
        if data.get("status", work.status) not in TRANSITIONS.get(work.status, set()):
            raise ApiFailure(
                "INVALID_REPAIR_TRANSITION", 409, "Переход статуса недоступен."
            )
        old_buildings = list(work.buildings.values_list("pk", flat=True))
        before = snapshot(work, old_buildings)
        work.version += 1
    building_ids = sorted(set(data.get("building_ids", old_buildings)))
    for field in EDITABLE_FIELDS:
        if field in data:
            setattr(work, field, data[field])
    if work.status == "ACTIVE" and before.get("status") != "ACTIVE":
        work.activated_at = now
    validate_repair(work, building_ids, now)
    work.updated_at = now
    work.processing_failed_version = None
    work.processing_attempts = 0
    work.save()
    if building_ids != sorted(old_buildings):
        work.buildings.set(building_ids)
    _new_revision(work, before, snapshot(work, building_ids), actor, "SAVE_REPAIR", now)
    return work


@transaction.atomic
def reprocess_repair(repair_id, version, actor, *, now=None):
    lock_dispatch()
    now = now or timezone.now()
    work = _get_locked(repair_id)
    check_version(work, version)
    if work.processing_failed_version != work.version:
        raise ApiFailure(
            "REPAIR_NOT_FAILED", 409, "Эта версия работы ещё не исчерпала попытки."
        )
    work.version += 1
    work.processing_failed_version = None
    work.processing_attempts = 0
    work.updated_at = now
    work.save(
        update_fields=[
            "version",
            "processing_failed_version",
            "processing_attempts",
            "updated_at",
        ]
    )
    data = snapshot(work, work.buildings.values_list("pk", flat=True))
    _new_revision(work, data, data, actor, "REPROCESS_REPAIR", now)
    return work
