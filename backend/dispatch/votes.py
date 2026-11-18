from datetime import timedelta

from django.conf import settings
from django.db.models import Exists, OuterRef

from repairs.models import RepairAffectedBuilding
from reports.models import Report

from .models import IncidentMembership


def lower_bound(now):
    return now - timedelta(minutes=settings.CLUSTER_WINDOW_MINUTES)


def window_filter(now):
    return {"received_at__gt": lower_bound(now), "received_at__lte": now}


def select_votes(reports):
    latest = {}
    for report in reports:
        previous = latest.get(report.reporter_session_id)
        if previous is None or (report.received_at, report.pk) > (
            previous.received_at,
            previous.pk,
        ):
            latest[report.reporter_session_id] = report
    return len(latest), sorted({report.building_id for report in latest.values()})


def meets_threshold(votes, buildings):
    return (
        votes >= settings.CLUSTER_MIN_VOTES
        and len(buildings) >= settings.CLUSTER_MIN_HOUSES
    )


def eligible_unlinked(zone_id, service, now):
    linked = IncidentMembership.objects.filter(ended_at__isnull=True).values(
        "report_id"
    )
    active = RepairAffectedBuilding.objects.filter(
        building_id=OuterRef("building_id"),
        repair__service=service,
        repair__status="ACTIVE",
    )
    return (
        Report.objects.filter(
            zone_id=zone_id,
            service=service,
            state=Report.State.WAITING_CLUSTER,
            cluster_excluded_reason__isnull=True,
            matched_repair__isnull=True,
            **window_filter(now),
        )
        .exclude(pk__in=linked)
        .exclude(Exists(active))
    )


def active_memberships(incident):
    return incident.memberships.filter(
        ended_at__isnull=True,
        report__service=incident.service,
        report__cluster_excluded_reason__isnull=True,
    )
