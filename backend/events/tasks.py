from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from repairs.models import RepairWork
from reports.models import Report

from .delivery import deliver_outbox
from .models import OutboxEvent
from .reconcile import reconcile
from .service import heartbeat


@shared_task(name="events.deliver_outbox")
def deliver_outbox_task():
    heartbeat("outbox")
    return deliver_outbox()


@shared_task(name="events.reconcile")
def reconcile_task():
    reconcile()


@shared_task(name="events.purge_outbox")
def purge_outbox(*, now=None):
    cutoff = (now or timezone.now()) - timedelta(days=settings.OUTBOX_RETENTION_DAYS)
    report_terminal = Report.objects.filter(pk=OuterRef("entity_id")).filter(
        Q(processed_revision__gte=OuterRef("revision"))
        | Q(processing_revision__gt=OuterRef("revision"))
        | Q(failed_revision=OuterRef("revision"))
        | Q(cluster_excluded_reason__isnull=False)
    )
    repair_terminal = RepairWork.objects.filter(pk=OuterRef("entity_id")).filter(
        Q(processed_version__gte=OuterRef("revision"))
        | Q(version__gt=OuterRef("revision"))
        | Q(processing_failed_version=OuterRef("revision"))
    )
    eligible = (
        OutboxEvent.objects.filter(state=OutboxEvent.State.SENT, sent_at__lt=cutoff)
        .annotate(
            report_terminal=Exists(report_terminal),
            repair_terminal=Exists(repair_terminal),
        )
        .filter(
            Q(type=OutboxEvent.Type.ENTITY_CHANGED)
            | Q(type=OutboxEvent.Type.PROCESS_REPORT, report_terminal=True)
            | Q(type=OutboxEvent.Type.PROCESS_REPAIR, repair_terminal=True)
        )
    )
    deleted, _ = eligible.delete()
    return deleted
