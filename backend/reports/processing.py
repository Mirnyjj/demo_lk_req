from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from catalog.selectors import building_service
from dispatch.aggregates import update_incident
from dispatch.clustering import attach_or_cluster, detach_member
from dispatch.locking import lock_buckets
from dispatch.models import OPEN_STATES, Incident
from dispatch.votes import eligible_unlinked
from events.service import audit, notify

from .classifier import classify_report
from .decision import decide_report_state
from .models import Report
from .repair_match import set_repair_link
from .revisions import active_membership


def _lock_reports(report_id, assignment, now):
    affected = Q(pk=report_id)
    if assignment:
        candidates = eligible_unlinked(assignment.zone_id, assignment.service, now)
        affected |= Q(pk__in=candidates.values("pk"))
    locked = Report.objects.select_for_update().filter(affected).order_by("pk")
    return next(report for report in list(locked) if report.pk == report_id)


@transaction.atomic
def process_report(report_id, revision, *, now=None):
    lock_buckets()
    now = now or timezone.now()
    original = Report.objects.filter(pk=report_id).first()
    if original is None:
        return
    membership = active_membership(report_id)
    service, symptom, version = classify_report(original)
    assignment = building_service(original.building_id, service)
    applicable = Q(pk=membership.incident_id) if membership else Q(pk__isnull=True)
    if assignment:
        applicable |= Q(
            zone_id=assignment.zone_id,
            service=assignment.service,
            state__in=OPEN_STATES,
        )
    incidents = {
        item.pk: item
        for item in Incident.objects.select_for_update()
        .filter(applicable)
        .order_by("pk")
    }
    report = _lock_reports(report_id, assignment, now)
    if (
        report.processing_revision != revision
        or report.processed_revision >= revision
        or report.failed_revision == revision
        or report.cluster_excluded_reason
    ):
        return
    before = {"state": report.state, "service": report.service}
    report.processing_reason = None
    report.symptom = symptom
    report.classifier_version = version
    report.service = assignment.service if assignment else None
    report.zone_id = assignment.zone_id if assignment else None
    if membership and (
        membership.original_zone_id != report.zone_id
        or incidents[membership.incident_id].service != report.service
    ):
        detach_member(membership, now, "RECLASSIFIED")
        membership = None

    if assignment is None:
        set_repair_link(report, None, now, end_reason="RECLASSIFIED")
        report.state, report.processing_reason = (
            Report.State.NEEDS_REVIEW,
            "SERVICE_UNSUPPORTED" if service else "UNKNOWN_SERVICE",
        )
    else:
        decide_report_state(report, membership, now)
    report.processing_attempts += 1
    report.processed_revision = revision
    report.failed_revision = None
    report.version += 1
    report.updated_at = now
    report.save()
    audit(
        "PROCESS_REPORT",
        "report",
        report,
        before=before,
        after={
            "state": report.state,
            "service": report.service,
            "processing_revision": revision,
        },
        now=now,
    )
    notify("report", report, now)
    cluster = None
    if report.state == Report.State.WAITING_CLUSTER:
        main = next(
            (
                item
                for item in incidents.values()
                if item.zone_id == report.zone_id and item.service == report.service
            ),
            None,
        )
        cluster = attach_or_cluster(report.zone_id, report.service, now, incident=main)
    for item in incidents.values():
        if not cluster or item.pk != cluster.pk:
            update_incident(item, now)
    Report.objects.filter(pk=report.pk).update(processed_at=timezone.now())
