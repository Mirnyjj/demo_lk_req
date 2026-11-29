from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from repairs.models import RepairWork
from reports.models import Report

from .models import OutboxEvent
from .service import enqueue, heartbeat


def _recover(kind, entity, current, now):
    event = enqueue(
        kind,
        entity._meta.model_name.replace("repairwork", "repair"),
        entity.pk,
        current,
        now,
    )
    if event is None or event.state != OutboxEvent.State.SENT:
        return
    OutboxEvent.objects.filter(
        pk=event.pk,
        state=OutboxEvent.State.SENT,
        sent_at__lte=now - timedelta(seconds=30),
        next_attempt_at__lte=now,
    ).update(
        state=OutboxEvent.State.PENDING,
        next_attempt_at=now,
        lease_owner=None,
        lease_until=None,
    )


@transaction.atomic
def reconcile(*, now=None):
    now = now or timezone.now()
    reports = Report.objects.filter(
        processed_revision__lt=F("processing_revision"),
        cluster_excluded_reason__isnull=True,
    ).filter(
        Q(failed_revision__isnull=True) | ~Q(failed_revision=F("processing_revision"))
    )
    for report in reports.iterator():
        _recover(
            OutboxEvent.Type.PROCESS_REPORT, report, report.processing_revision, now
        )
    repairs = RepairWork.objects.filter(processed_version__lt=F("version")).filter(
        Q(processing_failed_version__isnull=True)
        | ~Q(processing_failed_version=F("version"))
    )
    for work in repairs.iterator():
        _recover(OutboxEvent.Type.PROCESS_REPAIR, work, work.version, now)
    heartbeat("reconcile", now)
