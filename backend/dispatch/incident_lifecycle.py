from django.http import Http404

from config.errors import ApiFailure
from events.service import audit, notify
from reports.models import Report

from .models import OPEN_STATES, Incident, IncidentBucket, IncidentState


def get_locked(incident_id):
    incident = Incident.objects.select_for_update().filter(pk=incident_id).first()
    if incident is None:
        raise Http404
    return incident


def require_open(incident):
    if incident.state not in OPEN_STATES:
        raise ApiFailure("INCIDENT_CLOSED", 409, "Инцидент уже закрыт.")


def finish_change(incident, fields, action, before, after, actor, now, reason=""):
    incident.version += 1
    incident.save(update_fields=[*fields, "version"])
    audit(
        action,
        "incident",
        incident,
        actor=actor,
        before=before,
        after=after,
        now=now,
        reason=reason,
    )
    notify("incident", incident, now)
    return incident


def resolve_incident(incident, reason, actor, now):
    IncidentBucket.objects.filter(incident=incident).update(incident=None)
    memberships = incident.memberships.filter(ended_at__isnull=True)
    reports = list(
        Report.objects.select_for_update()
        .filter(pk__in=memberships.values("report_id"))
        .order_by("pk")
    )
    memberships.update(ended_at=now, end_reason="INCIDENT_RESOLVED")
    for report in reports:
        if not report.cluster_excluded_reason:
            report.cluster_excluded_reason = "INCIDENT_RESOLVED"
            report.state = Report.State.INCIDENT_RESOLVED
            report.processing_reason = None
        report.version += 1
        report.updated_at = now
        report.save(
            update_fields=[
                "state",
                "cluster_excluded_reason",
                "processing_reason",
                "version",
                "updated_at",
            ]
        )
        notify("report", report, now)
    before = {"state": incident.state}
    incident.state = IncidentState.RESOLVED
    incident.active_building_ids = []
    incident.vote_count = 0
    incident.vote_building_ids = []
    return finish_change(
        incident,
        ["state", "active_building_ids", "vote_count", "vote_building_ids"],
        "RESOLVE_INCIDENT",
        before,
        {"state": incident.state},
        actor,
        now,
        reason,
    )
