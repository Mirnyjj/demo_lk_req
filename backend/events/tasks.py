from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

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
    deleted, _ = OutboxEvent.objects.filter(
        state=OutboxEvent.State.SENT, sent_at__lt=cutoff
    ).delete()
    return deleted
