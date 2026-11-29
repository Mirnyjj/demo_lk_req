from rest_framework import serializers

from config.api import user_info
from repairs.api import RepairRecord
from repairs.models import RepairWork
from repairs.selectors import REPAIR_BUILDING_RELATIONS

from .models import Incident
from .representation import (
    AuditRecord,
    MembershipRecord,
    history_for,
    membership_history,
)


def houses(incident, active):
    prefetched = getattr(incident, "_prefetched_objects_cache", {}).get("memberships")
    if prefetched is None:
        relation = incident.memberships.select_related("original_building__district")
        if active:
            relation = relation.filter(
                ended_at__isnull=True,
                original_building_id__in=incident.active_building_ids,
            )
        entries = relation.order_by("linked_at", "pk")
    else:
        entries = sorted(prefetched, key=lambda item: (item.linked_at, item.pk))
        if active:
            active_ids = set(incident.active_building_ids)
            entries = [
                item
                for item in entries
                if item.ended_at is None and item.original_building_id in active_ids
            ]
    selected = {}
    for entry in entries:
        building = entry.original_building
        selected[building.pk] = {
            "id": building.pk,
            "label": building.label,
        }
    return list(selected.values())


class IncidentRecord(serializers.ModelSerializer):
    building_id = serializers.IntegerField()
    building = serializers.CharField(source="building.label")
    district = serializers.CharField(source="building.district.name")
    assignee = serializers.SerializerMethodField()
    active_buildings = serializers.SerializerMethodField()
    historical_buildings = serializers.SerializerMethodField()
    linked_repair_id = serializers.UUIDField(allow_null=True)
    last_linked_repair_id = serializers.UUIDField(allow_null=True)
    target_id = serializers.UUIDField(allow_null=True)

    class Meta:
        model = Incident
        fields = (
            "id",
            "building_id",
            "building",
            "district",
            "service",
            "state",
            "version",
            "assignee",
            "first_received_at",
            "last_received_at",
            "current_auto_priority",
            "current_auto_reasons",
            "peak_auto_priority",
            "peak_auto_reasons",
            "peak_auto_at",
            "manual_priority",
            "manual_priority_reason",
            "effective_priority",
            "vote_count",
            "vote_building_ids",
            "active_buildings",
            "historical_buildings",
            "needs_review",
            "review_reasons",
            "repair_coverage_issues",
            "linked_repair_id",
            "last_linked_repair_id",
            "target_id",
            "window_evaluated_at",
            "created_at",
        )

    def get_assignee(self, incident) -> dict | None:
        return user_info(incident.assignee) if incident.assignee_id else None

    def get_active_buildings(self, incident) -> list[dict]:
        return houses(incident, True)

    def get_historical_buildings(self, incident) -> list[dict]:
        return houses(incident, False)


class IncidentDetailRecord(IncidentRecord):
    memberships = serializers.SerializerMethodField()
    repairs = serializers.SerializerMethodField()
    audit = serializers.SerializerMethodField()

    class Meta(IncidentRecord.Meta):
        fields = (*IncidentRecord.Meta.fields, "memberships", "repairs", "audit")

    def get_memberships(self, incident) -> list[dict]:
        return MembershipRecord(membership_history(incident), many=True).data

    def get_repairs(self, incident) -> list[dict]:
        works = (
            RepairWork.objects.filter(
                buildings__pk__in=incident.active_building_ids,
                service=incident.service,
                status__in=["ACTIVE", "SCHEDULED"],
            )
            .distinct()
            .prefetch_related(*REPAIR_BUILDING_RELATIONS)
            .order_by("status", "planned_start", "pk")
        )
        return RepairRecord(works, many=True).data

    def get_audit(self, incident) -> list[dict]:
        return AuditRecord(history_for("incident", incident), many=True).data
