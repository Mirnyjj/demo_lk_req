from django.db import transaction
from django.http import Http404
from django.utils import timezone

from catalog.selectors import building_service
from config.api import check_version
from config.errors import ApiFailure
from dispatch.aggregates import update_incident
from dispatch.clustering import detach_member
from dispatch.locking import lock_buckets
from dispatch.models import Incident, IncidentMembership
from events.models import OutboxEvent
from events.service import audit, enqueue, notify

from .classifier import VERSION
from .models import Report


def active_membership(report_id):
    return IncidentMembership.objects.filter(
        report_id=report_id, ended_at__isnull=True
    ).first()


def request_revision(report, now):
    report.processing_revision += 1
    report.version += 1
    report.processing_attempts = 0
    report.failed_revision = None
    report.processing_requested_at = now
    report.updated_at = now
    if report.state == Report.State.PROCESSING_FAILED:
        report.state = Report.State.RECEIVED
    report.save()
    enqueue(
        OutboxEvent.Type.PROCESS_REPORT,
        "report",
        report.pk,
        report.processing_revision,
        now,
    )
    notify("report", report, now)
    return report


@transaction.atomic
def change_report(report_id, version, actor, *, service=None, reason="", now=None):
    lock_buckets()
    now = now or timezone.now()
    membership = active_membership(report_id)
    incident = (
        Incident.objects.select_for_update().get(pk=membership.incident_id)
        if membership
        else None
    )
    report = Report.objects.select_for_update().filter(pk=report_id).first()
    if report is None:
        raise Http404
    if report.cluster_excluded_reason:
        raise ApiFailure("REPORT_FINALIZED", 409, "Обработка сообщения завершена.")
    check_version(report, version)
    before = {
        "service": report.service,
        "classification_source": report.classification_source,
    }
    if service is not None:
        assignment = building_service(report.building_id, service)
        if assignment is None:
            raise ApiFailure(
                "SERVICE_UNSUPPORTED", message="Выбранная услуга отсутствует у дома."
            )
        if report.service != service:
            from .repair_match import set_repair_link

            set_repair_link(report, None, now, end_reason="RECLASSIFIED")
            if membership:
                detach_member(membership, now, "RECLASSIFIED")
            report.state = Report.State.RECEIVED
            report.processing_reason = None
        report.zone_id = assignment.zone_id
        report.service = service
        report.symptom = f"HELP_{service}"
        report.classification_source = "MANUAL"
        report.classifier_version = VERSION
    request_revision(report, now)
    if membership and before["service"] != report.service:
        update_incident(incident, now, force=True)
    audit(
        "CLASSIFY_REPORT" if service else "REPROCESS_REPORT",
        "report",
        report,
        actor=actor,
        before=before,
        after={
            "service": report.service,
            "classification_source": report.classification_source,
            "processing_revision": report.processing_revision,
        },
        reason=reason,
        now=now,
    )
    return report
