import uuid

from django.db import models
from django.utils import timezone

from catalog.choices import Service


class RepairWork(models.Model):
    class Type(models.TextChoices):
        PLANNED = "PLANNED", "Плановый"
        EMERGENCY = "EMERGENCY", "Аварийный"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Черновик"
        SCHEDULED = "SCHEDULED", "Запланирован"
        ACTIVE = "ACTIVE", "Активен"
        COMPLETED = "COMPLETED", "Завершён"
        CANCELLED = "CANCELLED", "Отменён"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service = models.CharField(max_length=10, choices=Service.choices)
    type = models.CharField(max_length=10, choices=Type.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    description = models.CharField(max_length=1000)
    source = models.CharField(max_length=500)
    planned_start = models.DateTimeField(null=True, blank=True)
    eta = models.DateTimeField(null=True, blank=True)
    actual_completed_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True, editable=False)
    buildings = models.ManyToManyField(
        "catalog.Building", through="RepairAffectedBuilding"
    )
    version = models.PositiveBigIntegerField(default=1)
    processed_version = models.PositiveBigIntegerField(default=0)
    processing_failed_version = models.PositiveBigIntegerField(null=True)
    processing_attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["service", "status", "planned_start"])]

    def __str__(self):
        return self.description


class RepairAffectedBuilding(models.Model):
    repair = models.ForeignKey(RepairWork, on_delete=models.CASCADE)
    building = models.ForeignKey("catalog.Building", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["repair", "building"], name="unique_repair_building"
            )
        ]
        indexes = [models.Index(fields=["building", "repair"])]


class RepairRevision(models.Model):
    repair = models.ForeignKey(
        RepairWork, on_delete=models.PROTECT, related_name="revisions"
    )
    version = models.PositiveBigIntegerField()
    before = models.JSONField()
    after = models.JSONField()
    occurred_at = models.DateTimeField(default=timezone.now)
    enqueued_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["repair", "version"], name="unique_repair_revision"
            )
        ]
        indexes = [models.Index(fields=["repair", "occurred_at", "version"])]
