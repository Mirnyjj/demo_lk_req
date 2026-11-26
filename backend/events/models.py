import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditEvent(models.Model):
    action = models.CharField(max_length=50)
    entity_type = models.CharField(max_length=20)
    entity_id = models.UUIDField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True
    )
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.CharField(max_length=500, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["entity_type", "entity_id", "occurred_at"])]


class OutboxEvent(models.Model):
    class Type(models.TextChoices):
        PROCESS_REPORT = "PROCESS_REPORT"
        PROCESS_REPAIR = "PROCESS_REPAIR"
        ENTITY_CHANGED = "ENTITY_CHANGED"

    class State(models.TextChoices):
        PENDING = "PENDING"
        LEASED = "LEASED"
        SENT = "SENT"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=24, choices=Type.choices)
    entity_type = models.CharField(max_length=20)
    entity_id = models.UUIDField()
    revision = models.PositiveBigIntegerField()
    payload = models.JSONField(default=dict)
    event_key = models.CharField(max_length=160, unique=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    attempts = models.PositiveIntegerField(default=0)
    state = models.CharField(
        max_length=10, choices=State.choices, default=State.PENDING
    )
    lease_owner = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)
    sent_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["state", "next_attempt_at"])]


class OutboxEventKey(models.Model):
    event_key = models.CharField(max_length=160, primary_key=True)
    created_at = models.DateTimeField(default=timezone.now)


class QueueHeartbeat(models.Model):
    name = models.CharField(max_length=32, primary_key=True)
    last_seen_at = models.DateTimeField()
