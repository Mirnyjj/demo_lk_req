import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone

from catalog.choices import Service


class ReporterSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(default=timezone.now)


class Report(models.Model):
    class State(models.TextChoices):
        RECEIVED = "RECEIVED"
        MATCHED_REPAIR = "MATCHED_REPAIR"
        WAITING_CLUSTER = "WAITING_CLUSTER"
        LINKED_INCIDENT = "LINKED_INCIDENT"
        NEEDS_REVIEW = "NEEDS_REVIEW"
        REPAIR_COMPLETED = "REPAIR_COMPLETED"
        INCIDENT_RESOLVED = "INCIDENT_RESOLVED"
        PROCESSING_FAILED = "PROCESSING_FAILED"

    class Classification(models.TextChoices):
        AUTO = "AUTO"
        RESIDENT = "RESIDENT"
        MANUAL = "MANUAL"

    class Symptom(models.TextChoices):
        HEATING = "HELP_HEATING"
        HOT_WATER = "HELP_HOT_WATER"
        POWER = "HELP_POWER"
        COLD_WATER = "HELP_COLD_WATER"
        WASTEWATER = "HELP_WASTEWATER"
        UNKNOWN = "UNKNOWN"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    building = models.ForeignKey("catalog.Building", on_delete=models.PROTECT)
    reporter_session = models.ForeignKey(ReporterSession, on_delete=models.PROTECT)
    owner = models.ForeignKey(
        "residents.ResidentProfile", on_delete=models.PROTECT, null=True
    )
    description = models.CharField(max_length=500, blank=True, default="")
    explicit_service = models.CharField(
        max_length=10, choices=Service.choices, null=True
    )
    service = models.CharField(max_length=10, choices=Service.choices, null=True)
    zone = models.ForeignKey("catalog.ServiceZone", on_delete=models.PROTECT, null=True)
    symptom = models.CharField(
        max_length=20, choices=Symptom.choices, default=Symptom.UNKNOWN
    )
    classification_source = models.CharField(
        max_length=12, choices=Classification.choices
    )
    classifier_version = models.CharField(max_length=20)
    service_choice_confirmed = models.BooleanField(default=False)
    service_mismatch = models.BooleanField(default=False)
    state = models.CharField(
        max_length=24, choices=State.choices, default=State.RECEIVED
    )
    processing_reason = models.CharField(max_length=40, null=True)
    matched_repair = models.ForeignKey(
        "repairs.RepairWork", on_delete=models.PROTECT, null=True, related_name="+"
    )
    completed_repair = models.ForeignKey(
        "repairs.RepairWork", on_delete=models.PROTECT, null=True, related_name="+"
    )
    cluster_excluded_reason = models.CharField(max_length=30, null=True)
    version = models.PositiveBigIntegerField(default=1)
    processing_revision = models.PositiveBigIntegerField(default=1)
    processed_revision = models.PositiveBigIntegerField(default=0)
    processed_at = models.DateTimeField(null=True)
    failed_revision = models.PositiveBigIntegerField(null=True)
    processing_attempts = models.PositiveSmallIntegerField(default=0)
    received_at = models.DateTimeField(default=timezone.now)
    processing_requested_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=["zone", "service", "received_at"]),
            models.Index(fields=["building", "service", "received_at"]),
            models.Index(fields=["reporter_session", "received_at"]),
            models.Index(fields=["state", "received_at"]),
        ]


class ReportRepairLink(models.Model):
    report = models.ForeignKey(
        Report, on_delete=models.PROTECT, related_name="repair_links"
    )
    repair = models.ForeignKey("repairs.RepairWork", on_delete=models.PROTECT)
    repair_version = models.PositiveBigIntegerField()
    linked_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True)
    end_reason = models.CharField(max_length=40, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["report"],
                condition=Q(ended_at__isnull=True),
                name="one_current_repair",
            )
        ]
        indexes = [models.Index(fields=["repair", "ended_at"])]


class IdempotencyRecord(models.Model):
    reporter_session = models.ForeignKey(ReporterSession, on_delete=models.CASCADE)
    key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    report = models.ForeignKey(Report, on_delete=models.PROTECT)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["reporter_session", "key"], name="unique_idempotency_key"
            )
        ]


class ReportRateLimit(models.Model):
    ip_digest = models.CharField(max_length=64, unique=True)


class ReportReceipt(models.Model):
    ip = models.ForeignKey(ReportRateLimit, on_delete=models.CASCADE)
    accepted_at = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["ip", "accepted_at"])]
