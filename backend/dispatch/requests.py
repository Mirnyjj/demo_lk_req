from rest_framework import serializers

from catalog.choices import Service
from config.api import ReasonBody

from .models import Priority


class ManualGroupBody(serializers.Serializer):
    report_ids = serializers.ListField(
        child=serializers.UUIDField(), allow_empty=False, max_length=500
    )
    reason = serializers.CharField(max_length=500)


class ClassifyBody(ReasonBody):
    service = serializers.ChoiceField(choices=Service.choices)


class PriorityBody(ReasonBody):
    priority = serializers.ChoiceField(choices=Priority.choices, allow_null=True)


class LinkBody(ReasonBody):
    repair_id = serializers.UUIDField()


class MergeBody(ReasonBody):
    target_id = serializers.UUIDField()
    target_version = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
