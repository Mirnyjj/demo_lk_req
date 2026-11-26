from datetime import timedelta

import redis
from django.conf import settings
from django.db import DatabaseError, connection
from django.db.models import F
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.response import Response

from events.models import OutboxEvent, QueueHeartbeat
from repairs.models import RepairWork
from reports.models import Report

from .api import ApiView

HealthStatus = inline_serializer(
    name="HealthStatus", fields={"status": serializers.CharField()}
)
ReadyStatus = inline_serializer(
    name="ReadyStatus",
    fields={
        "status": serializers.CharField(),
        "postgres": serializers.CharField(),
        "redis": serializers.CharField(),
        "periodic": serializers.CharField(),
        "oldest_outbox_age_seconds": serializers.FloatField(),
        "processing_failures": serializers.IntegerField(),
        "repair_processing_failures": serializers.IntegerField(),
    },
)


class LiveView(ApiView):
    authentication_classes = []

    @extend_schema(responses=HealthStatus)
    def get(self, request):
        return Response({"status": "ok"})


class ReadyView(ApiView):
    authentication_classes = []

    @extend_schema(responses={200: ReadyStatus, 503: HealthStatus})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            now = timezone.now()
            heartbeats = dict(
                QueueHeartbeat.objects.values_list("name", "last_seen_at")
            )
            oldest = (
                OutboxEvent.objects.exclude(state="SENT")
                .order_by("occurred_at")
                .first()
            )
            failures = Report.objects.filter(state="PROCESSING_FAILED").count()
            repair_failures = RepairWork.objects.filter(
                processing_failed_version=F("version")
            ).count()
        except DatabaseError:
            return Response({"status": "unavailable", "postgres": "error"}, status=503)

        try:
            with redis.Redis.from_url(
                settings.REDIS_URL, socket_connect_timeout=0.3, socket_timeout=0.3
            ) as broker:
                broker.ping()
            redis_status = "ok"
        except redis.RedisError:
            redis_status = "degraded"
        periodic = all(
            name in heartbeats and heartbeats[name] >= now - timedelta(seconds=40)
            for name in ("outbox", "reconcile", "windows")
        )
        return Response(
            {
                "status": "ok" if redis_status == "ok" and periodic else "degraded",
                "postgres": "ok",
                "redis": redis_status,
                "periodic": "ok" if periodic else "delayed",
                "oldest_outbox_age_seconds": max(
                    (now - oldest.occurred_at).total_seconds(), 0
                )
                if oldest
                else 0,
                "processing_failures": failures,
                "repair_processing_failures": repair_failures,
            }
        )
