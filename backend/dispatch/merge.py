from django.db import transaction
from django.http import Http404
from django.utils import timezone

from catalog.models import ServiceZoneAdjacency
from config.api import check_version
from config.errors import ApiFailure
from events.service import audit, notify
from reports.models import Report

from .actions import require_open
from .aggregates import update_incident
from .locking import lock_buckets
from .models import Incident, IncidentMembership, IncidentState


@transaction.atomic
def merge_incidents(
    source_id, target_id, version, target_version, reason, actor, *, now=None
):
    lock_buckets()
    now = now or timezone.now()
    incidents = {
        item.pk: item
        for item in Incident.objects.select_for_update()
        .filter(pk__in=[source_id, target_id])
        .order_by("pk")
    }
    if source_id not in incidents or target_id not in incidents:
        raise Http404
    source, target = incidents[source_id], incidents[target_id]
    for incident, expected in ((source, version), (target, target_version)):
        check_version(incident, expected)
        require_open(incident)
    first, second = sorted((source.zone_id, target.zone_id))
    if (
        source.service != target.service
        or not ServiceZoneAdjacency.objects.filter(
            first_zone_id=first, second_zone_id=second
        ).exists()
    ):
        raise ApiFailure(
            "INCOMPATIBLE_INCIDENTS", 409, "Нужны смежные основные зоны одной услуги."
        )
    source_members = source.memberships.filter(ended_at__isnull=True)
    moved = list(source_members)
    reports = list(
        Report.objects.select_for_update()
        .filter(pk__in=source_members.values("report_id"))
        .order_by("pk")
    )
    source_members.update(ended_at=now, end_reason="MERGED")
    IncidentMembership.objects.bulk_create(
        [
            IncidentMembership(
                incident=target,
                report_id=item.report_id,
                original_zone_id=item.original_zone_id,
                linked_at=now,
                linked_reason="MERGED",
            )
            for item in moved
        ]
    )
    for report in reports:
        report.version += 1
        report.updated_at = now
        report.save(update_fields=["version", "updated_at"])
        notify("report", report, now)

    source.state = IncidentState.MERGED
    source.target = target
    source.version += 1
    source.active_building_ids = []
    source.vote_count = 0
    source.vote_building_ids = []
    source.save(
        update_fields=[
            "state",
            "target",
            "version",
            "active_building_ids",
            "vote_count",
            "vote_building_ids",
        ]
    )
    if source.peak_auto_priority < target.peak_auto_priority:
        target.peak_auto_priority = source.peak_auto_priority
        target.peak_auto_reasons = source.peak_auto_reasons
        target.peak_auto_at = source.peak_auto_at
        target.save(
            update_fields=["peak_auto_priority", "peak_auto_reasons", "peak_auto_at"]
        )
    audit(
        "MERGE_INCIDENTS",
        "incident",
        source,
        actor=actor,
        before={"manual_priority": source.manual_priority},
        after={
            "target_id": str(target_id),
            "target_manual_priority": target.manual_priority,
        },
        reason=reason,
        now=now,
    )
    audit(
        "RECEIVE_MERGE",
        "incident",
        target,
        actor=actor,
        after={"source_id": str(source_id)},
        reason=reason,
        now=now,
    )
    notify("incident", source, now)
    return update_incident(target, now, force=True)
