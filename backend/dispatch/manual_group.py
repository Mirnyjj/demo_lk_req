from django.db import transaction
from django.utils import timezone

from config.errors import ApiFailure
from events.service import audit
from repairs.selectors import active_by_building
from reports.models import Report

from .aggregates import update_incident
from .clustering import add_members, create_incident, get_open_incident
from .locking import lock_buckets
from .models import IncidentMembership


@transaction.atomic
def manual_group(report_ids, reason, actor, *, now=None):
    lock_buckets()
    now = now or timezone.now()
    candidates = Report.objects.filter(pk__in=report_ids)
    candidate = candidates.first()
    if candidate is None or not candidate.zone_id or not candidate.service:
        raise ApiFailure(
            "INELIGIBLE_REPORTS", 409, "Нужны сигналы одной известной услуги и зоны."
        )
    incident = get_open_incident(candidate.zone_id, candidate.service)
    reports = list(candidates.select_for_update().order_by("pk"))
    houses = {report.building_id for report in reports}
    matches = active_by_building(houses, candidate.service)
    if (
        len(reports) != len(set(report_ids))
        or any(
            report.zone_id != candidate.zone_id
            or report.service != candidate.service
            or report.cluster_excluded_reason
            or matches[report.building_id]
            or report.matched_repair_id
            or report.state in (Report.State.RECEIVED, Report.State.PROCESSING_FAILED)
            for report in reports
        )
        or IncidentMembership.objects.filter(
            report_id__in=report_ids, ended_at__isnull=True
        ).exists()
    ):
        raise ApiFailure(
            "INELIGIBLE_REPORTS", 409, "Один из сигналов недоступен для объединения."
        )
    if incident is None:
        return create_incident(
            candidate.zone_id,
            candidate.service,
            reports,
            now,
            reason=reason,
            actor=actor,
        )
    add_members(incident, reports, now, reason="MANUAL_GROUP")
    audit(
        "ADD_REPORTS",
        "incident",
        incident,
        actor=actor,
        after={"report_ids": [str(item.pk) for item in reports]},
        reason=reason,
        now=now,
    )
    return update_incident(incident, now, force=True)
