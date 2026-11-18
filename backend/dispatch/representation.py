from rest_framework import serializers

from config.api import user_info
from events.models import AuditEvent
from reports.models import Report, ReportRepairLink

from .models import IncidentMembership


class AuditRecord(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditEvent
        fields = ("action", "occurred_at", "actor", "before", "after", "reason")

    def get_actor(self, item) -> dict | None:
        return user_info(item.actor) if item.actor_id else None


class MembershipRecord(serializers.ModelSerializer):
    report_id = serializers.UUIDField()
    incident_id = serializers.UUIDField()
    original_zone_id = serializers.IntegerField()
    building_id = serializers.IntegerField(source="report.building_id")
    address = serializers.CharField(source="report.building.label")
    received_at = serializers.DateTimeField(source="report.received_at")

    class Meta:
        model = IncidentMembership
        fields = (
            "report_id",
            "incident_id",
            "building_id",
            "address",
            "original_zone_id",
            "received_at",
            "linked_at",
            "ended_at",
            "linked_reason",
            "end_reason",
        )


class RepairLinkRecord(serializers.ModelSerializer):
    repair_id = serializers.UUIDField()

    class Meta:
        model = ReportRepairLink
        fields = ("repair_id", "repair_version", "linked_at", "ended_at", "end_reason")


def history_for(kind, entity):
    return (
        AuditEvent.objects.filter(entity_type=kind, entity_id=entity.pk)
        .select_related("actor")
        .order_by("-occurred_at", "-pk")
    )


def membership_history(entity):
    return entity.memberships.select_related("report__building__district").order_by(
        "linked_at", "pk"
    )


class ReportRecord(serializers.ModelSerializer):
    building_id = serializers.IntegerField()
    zone_id = serializers.IntegerField(allow_null=True)
    zone = serializers.CharField(source="zone.code", allow_null=True)
    address = serializers.CharField(source="building.label")
    matched_repair_id = serializers.UUIDField(allow_null=True)
    completed_repair_id = serializers.UUIDField(allow_null=True)
    incident_id = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = (
            "id",
            "building_id",
            "address",
            "zone_id",
            "zone",
            "description",
            "explicit_service",
            "service",
            "symptom",
            "classification_source",
            "classifier_version",
            "service_choice_confirmed",
            "service_mismatch",
            "state",
            "processing_reason",
            "matched_repair_id",
            "completed_repair_id",
            "incident_id",
            "cluster_excluded_reason",
            "version",
            "processing_revision",
            "processed_revision",
            "failed_revision",
            "processing_attempts",
            "received_at",
            "processing_requested_at",
            "updated_at",
        )

    def get_incident_id(self, report) -> str | None:
        if hasattr(report, "current_incident_id"):
            result = report.current_incident_id
        else:
            result = (
                report.memberships.filter(ended_at__isnull=True)
                .values_list("incident_id", flat=True)
                .first()
            )
        return str(result) if result else None


class ReportDetailRecord(ReportRecord):
    memberships = serializers.SerializerMethodField()
    repair_links = serializers.SerializerMethodField()
    audit = serializers.SerializerMethodField()

    class Meta(ReportRecord.Meta):
        fields = (*ReportRecord.Meta.fields, "memberships", "repair_links", "audit")

    def get_memberships(self, report) -> list[dict]:
        return MembershipRecord(membership_history(report), many=True).data

    def get_repair_links(self, report) -> list[dict]:
        return RepairLinkRecord(
            report.repair_links.order_by("linked_at", "pk"), many=True
        ).data

    def get_audit(self, report) -> list[dict]:
        return AuditRecord(history_for("report", report), many=True).data
