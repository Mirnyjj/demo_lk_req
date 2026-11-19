from django.db import transaction

from events.service import audit, notify
from reports.models import Report

from .aggregates import update_incident
from .models import OPEN_STATES, Incident, IncidentBucket, IncidentMembership
from .votes import eligible_unlinked, meets_threshold, select_votes


def get_open_incident(building_id, service):
    bucket = IncidentBucket.objects.filter(
        building_id=building_id, service=service
    ).values("incident_id")[:1]
    return (
        Incident.objects.select_for_update()
        .filter(pk__in=bucket, state__in=OPEN_STATES)
        .first()
    )


def add_members(incident, reports, now, *, reason="GROUPED"):
    IncidentMembership.objects.bulk_create(
        [
            IncidentMembership(
                incident=incident,
                report=report,
                original_building_id=report.building_id,
                linked_at=now,
                linked_reason=reason,
            )
            for report in reports
        ]
    )
    for report in reports:
        report.state = Report.State.LINKED_INCIDENT
        report.processing_reason = None
        report.version += 1
        report.updated_at = now
    Report.objects.bulk_update(
        reports, ["state", "version", "updated_at", "processing_reason"]
    )
    for report in reports:
        notify("report", report, now)


def attach_or_cluster(building_id, service, now):
    incident = get_open_incident(building_id, service)
    reports = list(
        eligible_unlinked(building_id, service, now).select_for_update().order_by("pk")
    )
    if not reports:
        return incident
    if incident:
        add_members(incident, reports, now)
        return update_incident(incident, now, force=True)
    votes, _ = select_votes(reports)
    if not meets_threshold(votes):
        return None
    return create_incident(building_id, service, reports, now)


def create_incident(
    building_id, service, reports, now, *, reason="GROUPED", actor=None
):
    dates = [report.received_at for report in reports]
    incident = Incident.objects.create(
        building_id=building_id,
        service=service,
        first_received_at=min(dates),
        last_received_at=max(dates),
        created_at=now,
    )
    IncidentBucket.objects.update_or_create(
        building_id=building_id, service=service, defaults={"incident": incident}
    )
    add_members(incident, reports, now, reason="MANUAL_GROUP" if actor else "GROUPED")
    audit(
        "CREATE_INCIDENT",
        "incident",
        incident,
        actor=actor,
        after={"report_ids": [str(item.pk) for item in reports]},
        reason=reason,
        now=now,
    )
    return update_incident(incident, now, new=True)


@transaction.atomic
def detach_member(member, now, reason):
    member.ended_at = now
    member.end_reason = reason
    member.save(update_fields=["ended_at", "end_reason"])
