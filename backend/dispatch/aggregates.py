from events.service import audit, notify
from repairs.selectors import active_by_building
from reports.models import Report

from .priority import automatic_priority
from .votes import active_memberships, lower_bound, meets_threshold, select_votes


def repair_coverage(incident, building_ids):
    return _coverage(active_by_building(building_ids, incident.service))


def _coverage(matches):
    repair_ids = {value for items in matches.values() for value in items}
    if len(repair_ids) == 1 and all(len(items) == 1 for items in matches.values()):
        return next(iter(repair_ids)), []
    if not repair_ids:
        return None, []
    issues = [
        {
            "building_id": building_id,
            "reason": (
                "NO_ACTIVE_REPAIR"
                if not items
                else "AMBIGUOUS_REPAIR"
                if len(items) > 1
                else "DIFFERENT_REPAIR"
            ),
        }
        for building_id, items in matches.items()
    ]
    return None, issues


def _priority_values(incident, active, count, votes, now):
    current, reasons = automatic_priority(active, incident.service, count, votes)
    peak = incident.peak_auto_priority
    best = {
        "peak_auto_priority": peak,
        "peak_auto_reasons": incident.peak_auto_reasons,
        "peak_auto_at": incident.peak_auto_at,
    }
    if current < peak or not incident.peak_auto_at:
        best = {
            "peak_auto_priority": current,
            "peak_auto_reasons": reasons,
            "peak_auto_at": now,
        }
    return {
        **best,
        "current_auto_priority": current,
        "current_auto_reasons": reasons,
        "effective_priority": incident.manual_priority or best["peak_auto_priority"],
    }


def update_incident(incident, now, *, new=False, force=False):
    active = list(active_memberships(incident).select_related("report__building"))
    visible_houses = sorted({entry.report.building_id for entry in active})
    matching_repairs = active_by_building(visible_houses, incident.service)
    votes = [
        entry.report
        for entry in active
        if lower_bound(now) < entry.report.received_at <= now
        and not entry.report.matched_repair_id
        and not matching_repairs[entry.report.building_id]
        and entry.report.state == Report.State.LINKED_INCIDENT
    ]
    count, vote_houses = select_votes(votes)
    priority = _priority_values(incident, active, count, vote_houses, now)
    new_repair, issues = _coverage(matching_repairs)
    review = [
        reason
        for reason in incident.review_reasons
        if reason == "ADDRESS_ROUTING_CONFLICT"
    ]
    last_link = incident.last_linked_repair_id
    if incident.linked_repair_id and incident.linked_repair_id != new_repair:
        last_link = incident.linked_repair_id
        audit(
            "REPAIR_LINK_CHANGED",
            "incident",
            incident,
            now=now,
            before={"repair_id": str(last_link)},
            after={"repair_id": str(new_repair) if new_repair else None},
        )
    if not new_repair:
        if not visible_houses and last_link:
            review.append("REPAIR_COMPLETED_CLOSE_REQUIRED")
        elif issues or last_link:
            review.append("REPAIR_COVERAGE_CHANGED")
    if not meets_threshold(count):
        review.append("BELOW_THRESHOLD")
    all_reports = [
        item.report.received_at
        for item in incident.memberships.select_related("report")
    ]
    changed_values = {
        **priority,
        "active_building_ids": visible_houses,
        "vote_count": count,
        "vote_building_ids": vote_houses,
        "linked_repair_id": new_repair,
        "last_linked_repair_id": last_link,
        "repair_coverage_issues": issues,
        "needs_review": bool(review),
        "review_reasons": review,
        "first_received_at": min(all_reports, default=incident.first_received_at),
        "last_received_at": max(all_reports, default=incident.last_received_at),
    }
    changed = {
        key: val for key, val in changed_values.items() if val != getattr(incident, key)
    }
    for key, val in changed.items():
        setattr(incident, key, val)
    if (changed or force) and not new:
        incident.version += 1
    incident.window_evaluated_at = now
    incident.save(update_fields=["window_evaluated_at", "version", *changed])
    if changed or force:
        notify("incident", incident, now)
    return incident
