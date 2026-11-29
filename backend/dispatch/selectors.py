from django.db.models import Exists, OuterRef, Prefetch, Q
from rest_framework import serializers

from catalog.choices import Service
from config.api import AwareDateTimeField
from config.errors import ApiFailure
from repairs.models import RepairWork
from repairs.selectors import REPAIR_BUILDING_RELATIONS
from reports.models import Report

from .models import OPEN_STATES, Incident, IncidentMembership, IncidentState, Priority


class DispatchFilters(serializers.Serializer):
    district_id = serializers.IntegerField(
        min_value=1, max_value=2**63 - 1, required=False
    )
    service = serializers.ChoiceField(choices=Service.choices, required=False)
    state = serializers.CharField(max_length=24, required=False)
    priority = serializers.ChoiceField(choices=Priority.choices, required=False)
    created_from = AwareDateTimeField(required=False)
    created_to = AwareDateTimeField(required=False)


def _with_period(query, field, filters):
    after, before = filters.get("created_from"), filters.get("created_to")
    if after is not None and before is not None and after >= before:
        raise ApiFailure(
            "INVALID_DATE_RANGE", message="Конец периода должен быть позже начала."
        )
    if after is not None:
        query = query.filter(**{f"{field}__gte": after})
    if before is not None:
        query = query.filter(**{f"{field}__lt": before})
    return query


def _state_filter(values, permitted):
    if values not in permitted and values != "ALL":
        raise ApiFailure("INVALID_STATE", message="Выберите допустимое состояние.")


def incident_results(filters):
    query = Incident.objects.select_related(
        "building__district", "assignee"
    ).prefetch_related(
        Prefetch(
            "memberships",
            queryset=IncidentMembership.objects.select_related(
                "original_building__district"
            ),
        )
    )
    state = filters.get("state")
    if state is None:
        query = query.filter(state__in=OPEN_STATES)
    elif state != "ALL":
        _state_filter(state, IncidentState.values)
        query = query.filter(state=state)
    for key, field in (("service", "service"), ("priority", "effective_priority")):
        if key in filters:
            query = query.filter(**{field: filters[key]})
    current = IncidentMembership.objects.filter(
        incident_id=OuterRef("pk"), ended_at__isnull=True
    )
    if "district_id" in filters:
        district = filters["district_id"]
        query = query.filter(
            Q(building__district_id=district)
            | Exists(current.filter(original_building__district_id=district))
        )
    return _with_period(query, "created_at", filters).order_by(
        "effective_priority", "first_received_at", "pk"
    )


def report_results(filters):
    query = Report.objects.select_related("building__district")
    if "service" in filters:
        query = query.filter(service=filters["service"])
    if filters.get("state", "ALL") != "ALL":
        _state_filter(filters["state"], Report.State.values)
        query = query.filter(state=filters["state"])
    if "district_id" in filters:
        district = filters["district_id"]
        query = query.filter(building__district_id=district)
    if "priority" in filters:
        query = query.filter(
            Exists(
                IncidentMembership.objects.filter(
                    report_id=OuterRef("pk"),
                    ended_at__isnull=True,
                    incident__effective_priority=filters["priority"],
                )
            )
        )
    return _with_period(query, "received_at", filters).order_by("-received_at", "pk")


def repair_results(filters):
    query = RepairWork.objects.prefetch_related(*REPAIR_BUILDING_RELATIONS)
    state = filters.get("state", "ALL")
    if state != "ALL":
        _state_filter(state, RepairWork.Status.values)
        query = query.filter(status=state)
    if "service" in filters:
        query = query.filter(service=filters["service"])
    if "district_id" in filters:
        query = query.filter(buildings__district_id=filters["district_id"])
    return (
        _with_period(query, "created_at", filters)
        .distinct()
        .order_by("-updated_at", "pk")
    )
