from rest_framework import serializers

from catalog.choices import Service
from repairs.models import RepairWork


class ReporterSessionResponse(serializers.Serializer):
    csrf_token = serializers.CharField()


class AddressResponse(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    district = serializers.CharField()
    services = serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices)
    )


class ReportBody(serializers.Serializer):
    building_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    description = serializers.CharField(min_length=3, max_length=500)
    service = serializers.ChoiceField(
        choices=Service.choices, allow_null=True, required=False
    )
    service_choice_confirmed = serializers.BooleanField(default=False)
    confirmation_token = serializers.CharField(
        max_length=1024, allow_null=True, required=False
    )

    def validate_description(self, value):
        return value.replace("\r\n", "\n").replace("\r", "\n").strip()

    def to_internal_value(self, data):
        if isinstance(data, dict) and isinstance(data.get("description"), str):
            data = {
                **data,
                "description": self.validate_description(data["description"]),
            }
        return super().to_internal_value(data)


class PublicWork(serializers.Serializer):
    service = serializers.ChoiceField(choices=Service.choices)
    type = serializers.ChoiceField(choices=RepairWork.Type.choices)
    status = serializers.ChoiceField(choices=["SCHEDULED", "ACTIVE", "COMPLETED"])
    description = serializers.CharField()
    planned_start = serializers.DateTimeField(allow_null=True)
    eta = serializers.DateTimeField(allow_null=True)
    actual_completed_at = serializers.DateTimeField(allow_null=True)
    updated_at = serializers.DateTimeField()


class CurrentWork(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["NONE", "SINGLE", "MULTIPLE"])
    work = PublicWork(allow_null=True)


class BuildingStatus(serializers.Serializer):
    service = serializers.ChoiceField(choices=Service.choices, allow_null=True)
    current_work = CurrentWork()
    planned_work = PublicWork(allow_null=True)
    has_overdue_start = serializers.BooleanField()
    evaluated_at = serializers.DateTimeField()


class ReportStatus(BuildingStatus):
    public_status = serializers.CharField()
    message = serializers.CharField()
    status_url = serializers.CharField()
    completed_work = PublicWork(allow_null=True)
    processing_delayed = serializers.BooleanField()
    status_updated_at = serializers.DateTimeField()


class ServiceParam(serializers.Serializer):
    service = serializers.ChoiceField(choices=Service.choices)
