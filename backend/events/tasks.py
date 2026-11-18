from celery import shared_task

from .delivery import deliver_outbox
from .reconcile import reconcile
from .service import heartbeat


@shared_task(name="events.deliver_outbox")
def deliver_outbox_task():
    heartbeat("outbox")
    return deliver_outbox()


@shared_task(name="events.reconcile")
def reconcile_task():
    reconcile()
