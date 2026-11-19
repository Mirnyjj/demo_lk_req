from django.db import transaction
from django.utils import timezone

from events.service import heartbeat, notify
from reports.models import Report

from .aggregates import update_incident
from .locking import lock_dispatch
from .models import OPEN_STATES, Incident
from .votes import lower_bound


@transaction.atomic
def evaluate_windows(*, now=None):
    lock_dispatch()
    now = now or timezone.now()
    incidents = list(
        Incident.objects.select_for_update()
        .filter(state__in=OPEN_STATES)
        .order_by("pk")
    )
    expired = (
        Report.objects.select_for_update()
        .filter(state=Report.State.WAITING_CLUSTER, received_at__lte=lower_bound(now))
        .order_by("pk")
    )
    for report in expired:
        report.state = Report.State.NEEDS_REVIEW
        report.processing_reason = "WINDOW_EXPIRED"
        report.version += 1
        report.updated_at = now
        report.save(
            update_fields=["state", "processing_reason", "version", "updated_at"]
        )
        notify("report", report, now)
    for incident in incidents:
        update_incident(incident, now)
    heartbeat("windows", now)
