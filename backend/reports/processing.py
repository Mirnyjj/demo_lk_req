from django.db import transaction
from django.utils import timezone

from catalog.selectors import building_service
from dispatch.aggregates import update_incident
from dispatch.clustering import attach_or_cluster, detach_member
from dispatch.locking import lock_dispatch
from dispatch.models import Incident
from events.service import audit, notify

from .classifier import classify_report
from .decision import decide_report_state
from .models import Report
from .repair_match import set_repair_link
from .revisions import active_membership


@transaction.atomic
def process_report(report_id, revision, *, now=None):
    lock_dispatch()
    now = now or timezone.now()
    report = Report.objects.select_for_update().filter(pk=report_id).first()
    if (
        report is None
        or report.processing_revision != revision
        or report.processed_revision >= revision
        or report.failed_revision == revision
        or report.cluster_excluded_reason
    ):
        return
    membership = active_membership(report_id)
    incident = (
        Incident.objects.select_for_update().get(pk=membership.incident_id)
        if membership
        else None
    )
    service, symptom, version = classify_report(report)
    assignment = building_service(report.building_id, service)
    before = {"state": report.state, "service": report.service}
    report.processing_reason = None
    report.symptom = symptom
    report.classifier_version = version
    report.service = assignment.service if assignment else None
    if membership and (
        membership.original_building_id != report.building_id
        or incident.service != report.service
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
        cluster = attach_or_cluster(report.building_id, report.service, now)
    if incident and (not cluster or incident.pk != cluster.pk):
        update_incident(incident, now)
    Report.objects.filter(pk=report.pk).update(processed_at=timezone.now())
