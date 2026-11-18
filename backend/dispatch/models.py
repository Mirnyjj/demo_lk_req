import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from catalog.choices import Service


class IncidentState(models.TextChoices):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"
    MERGED = "MERGED"


OPEN_STATES = (IncidentState.OPEN, IncidentState.INVESTIGATING)


class Priority(models.TextChoices):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class IncidentBucket(models.Model):
    zone = models.ForeignKey("catalog.ServiceZone", on_delete=models.PROTECT)
    service = models.CharField(max_length=10, choices=Service.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "service"], name="unique_incident_bucket"
            )
        ]


class Incident(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    zone = models.ForeignKey("catalog.ServiceZone", on_delete=models.PROTECT)
    service = models.CharField(max_length=10, choices=Service.choices)
    state = models.CharField(
        max_length=16, choices=IncidentState.choices, default=IncidentState.OPEN
    )
    version = models.PositiveBigIntegerField(default=1)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    first_received_at = models.DateTimeField()
    last_received_at = models.DateTimeField()
    current_auto_priority = models.CharField(
        max_length=2, choices=Priority.choices, default=Priority.P3
    )
    current_auto_reasons = models.JSONField(default=list)
    peak_auto_priority = models.CharField(
        max_length=2, choices=Priority.choices, default=Priority.P3
    )
    peak_auto_reasons = models.JSONField(default=list)
    peak_auto_at = models.DateTimeField(null=True)
    manual_priority = models.CharField(
        max_length=2, choices=Priority.choices, null=True
    )
    manual_priority_reason = models.CharField(max_length=500, null=True)
    effective_priority = models.CharField(
        max_length=2, choices=Priority.choices, default=Priority.P3
    )
    vote_count = models.PositiveIntegerField(default=0)
    vote_building_ids = models.JSONField(default=list)
    active_building_ids = models.JSONField(default=list)
    needs_review = models.BooleanField(default=False)
    review_reasons = models.JSONField(default=list)
    repair_coverage_issues = models.JSONField(default=list)
    linked_repair = models.ForeignKey(
        "repairs.RepairWork", on_delete=models.PROTECT, null=True, related_name="+"
    )
    last_linked_repair = models.ForeignKey(
        "repairs.RepairWork", on_delete=models.PROTECT, null=True, related_name="+"
    )
    target = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, related_name="merged_sources"
    )
    window_evaluated_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["zone", "service"],
                condition=Q(state__in=OPEN_STATES),
                name="unique_open_incident",
            )
        ]
        indexes = [
            models.Index(fields=["state", "effective_priority", "first_received_at"])
        ]


class IncidentMembership(models.Model):
    report = models.ForeignKey(
        "reports.Report", on_delete=models.PROTECT, related_name="memberships"
    )
    incident = models.ForeignKey(
        Incident, on_delete=models.PROTECT, related_name="memberships"
    )
    original_zone = models.ForeignKey("catalog.ServiceZone", on_delete=models.PROTECT)
    linked_at = models.DateTimeField(default=timezone.now)
    linked_reason = models.CharField(max_length=40, default="GROUPED")
    ended_at = models.DateTimeField(null=True)
    end_reason = models.CharField(max_length=40, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["report"],
                condition=Q(ended_at__isnull=True),
                name="one_current_incident",
            )
        ]
        indexes = [models.Index(fields=["incident", "ended_at", "original_zone"])]
