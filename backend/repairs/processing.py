from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from dispatch.locking import lock_dispatch
from dispatch.models import OPEN_STATES, Incident, IncidentMembership
from dispatch.votes import window_filter
from events.service import notify
from reports.models import Report
from reports.revisions import request_revision

from .models import RepairWork


def _affected_report_ids(repair, revisions, now):
    affected = Q(pk__isnull=True)
    pairs = {}
    for revision in revisions:
        for value in (revision.before, revision.after):
            if value.get("building_ids"):
                pairs.setdefault(value["service"], set()).update(value["building_ids"])
    incident_ids = set()
    for service, houses in pairs.items():
        affected |= Q(
            Q(service=service) | Q(service__isnull=True),
            building_id__in=houses,
            **window_filter(now),
        )
        incident_ids.update(
            IncidentMembership.objects.filter(
                ended_at__isnull=True,
                incident__state__in=OPEN_STATES,
                incident__service=service,
                report__building_id__in=houses,
                report__cluster_excluded_reason__isnull=True,
            ).values_list("incident_id", flat=True)
        )
    list(
        Incident.objects.select_for_update().filter(pk__in=incident_ids).order_by("pk")
    )
    affected |= Q(
        memberships__incident_id__in=incident_ids, memberships__ended_at__isnull=True
    )
    affected |= Q(repair_links__repair=repair)
    return (
        Report.objects.filter(affected, cluster_excluded_reason__isnull=True)
        .values("pk")
        .distinct()
    )


@transaction.atomic
def process_repair(repair_id, version, *, now=None):
    lock_dispatch()
    now = now or timezone.now()
    work = RepairWork.objects.filter(pk=repair_id).first()
    if (
        not work
        or work.version != version
        or work.processed_version >= version
        or work.processing_failed_version == version
    ):
        return
    revisions = work.revisions.filter(
        version__gt=work.processed_version, version__lte=version
    ).order_by("version")
    reports = list(
        Report.objects.select_for_update()
        .filter(pk__in=_affected_report_ids(work, revisions, now))
        .order_by("pk")
    )
    work = RepairWork.objects.select_for_update().get(pk=repair_id)
    for report in reports:
        request_revision(report, now)
    revisions.update(enqueued_at=now)
    work.processed_version = version
    work.processing_attempts += 1
    work.save(update_fields=["processed_version", "processing_attempts"])
    notify("repair_processing", work, now)
