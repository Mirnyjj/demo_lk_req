from django.db import transaction
from django.utils import timezone

from config.api import check_version
from config.errors import ApiFailure

from .aggregates import repair_coverage
from .incident_lifecycle import (
    finish_change,
    get_locked,
    require_open,
    resolve_incident,
)
from .locking import lock_dispatch
from .manual_group import manual_group as manual_group
from .models import IncidentState
from .votes import active_memberships


@transaction.atomic
def apply_action(incident_id, action, data, actor, *, now=None):
    lock_dispatch()
    now = now or timezone.now()
    incident = get_locked(incident_id)
    check_version(incident, data["version"])
    require_open(incident)
    if action == "claim":
        if incident.state != IncidentState.OPEN or incident.assignee_id:
            raise ApiFailure(
                "INCIDENT_CLAIMED", 409, "У инцидента уже есть ответственный."
            )
        incident.state, incident.assignee = IncidentState.INVESTIGATING, actor
        return finish_change(
            incident,
            ["state", "assignee"],
            "CLAIM_INCIDENT",
            {"state": "OPEN"},
            {"state": incident.state, "assignee_id": actor.pk},
            actor,
            now,
        )
    if action == "resolve":
        return resolve_incident(incident, data["reason"], actor, now)
    if action == "priority":
        before = {
            "manual_priority": incident.manual_priority,
            "effective_priority": incident.effective_priority,
        }
        incident.manual_priority = data["priority"]
        incident.manual_priority_reason = (
            data["reason"] if incident.manual_priority else None
        )
        incident.effective_priority = (
            incident.manual_priority or incident.peak_auto_priority
        )
        return finish_change(
            incident,
            ["manual_priority", "manual_priority_reason", "effective_priority"],
            "UPDATE_PRIORITY",
            before,
            {
                "manual_priority": incident.manual_priority,
                "effective_priority": incident.effective_priority,
            },
            actor,
            now,
            data["reason"],
        )
    return _link_repair(incident, data["repair_id"], data["reason"], actor, now)


def _link_repair(incident, repair_id, reason, actor, now):
    houses = set(
        active_memberships(incident).values_list("report__building_id", flat=True)
    )
    correct, issues = repair_coverage(incident, houses)
    if correct != repair_id:
        raise ApiFailure(
            "INVALID_REPAIR_LINK",
            409,
            "Работа не покрывает все активные дома однозначно.",
            fields=issues,
        )
    previous = incident.linked_repair_id
    if previous and previous != repair_id:
        incident.last_linked_repair_id = previous
    incident.linked_repair_id = repair_id
    return finish_change(
        incident,
        ["linked_repair", "last_linked_repair"],
        "LINK_REPAIR",
        {"repair_id": str(previous) if previous else None},
        {"repair_id": str(repair_id)},
        actor,
        now,
        reason,
    )
