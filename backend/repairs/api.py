from django.db.models import prefetch_related_objects
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers
from rest_framework.response import Response

from catalog.choices import Service
from config.api import (
    AwareDateTimeField,
    DispatchPagination,
    DispatchView,
    VersionBody,
    read,
)
from dispatch.selectors import DispatchFilters, repair_results

from .models import RepairWork
from .selectors import REPAIR_BUILDING_RELATIONS
from .service import reprocess_repair, save_repair


class RepairBody(serializers.Serializer):
    service = serializers.ChoiceField(choices=Service.choices)
    type = serializers.ChoiceField(choices=RepairWork.Type.choices)
    status = serializers.ChoiceField(choices=RepairWork.Status.choices, required=False)
    description = serializers.CharField(max_length=1000)
    source = serializers.CharField(max_length=500)
    building_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
        max_length=500,
        required=False,
    )
    planned_start = AwareDateTimeField(allow_null=True, required=False)
    eta = AwareDateTimeField(allow_null=True, required=False)
    actual_completed_at = AwareDateTimeField(allow_null=True, required=False)
    version = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)


class RepairBuilding(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    services = serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices)
    )


class RepairRecord(serializers.ModelSerializer):
    building_ids = serializers.SerializerMethodField()
    buildings = serializers.SerializerMethodField()

    class Meta:
        model = RepairWork
        fields = (
            "id",
            "service",
            "type",
            "status",
            "description",
            "source",
            "planned_start",
            "eta",
            "actual_completed_at",
            "activated_at",
            "building_ids",
            "buildings",
            "version",
            "processed_version",
            "processing_failed_version",
            "processing_attempts",
            "updated_at",
        )

    def get_building_ids(self, work) -> list[int]:
        return sorted(house.pk for house in work.buildings.all())

    def to_representation(self, instance):
        prefetch_related_objects([instance], *REPAIR_BUILDING_RELATIONS)
        return super().to_representation(instance)

    @extend_schema_field(RepairBuilding(many=True))
    def get_buildings(self, work):
        return [
            {
                "id": house.pk,
                "label": house.label,
                "services": sorted(
                    assignment.service for assignment in house.services.all()
                ),
            }
            for house in sorted(work.buildings.all(), key=lambda item: item.pk)
        ]


class RepairListView(DispatchView):
    pagination_class = DispatchPagination

    @extend_schema(parameters=[DispatchFilters], responses=RepairRecord(many=True))
    def get(self, request):
        query = request.query_params.copy()
        if "status" in query and "state" not in query:
            query["state"] = query["status"]
        works = repair_results(read(DispatchFilters, query))
        return self.pagination_class().response(
            request, works, lambda page: RepairRecord(page, many=True).data, self
        )

    @extend_schema(request=RepairBody, responses={201: RepairRecord})
    def post(self, request):
        work = save_repair(read(RepairBody, request.data), actor=request.user)
        return Response(RepairRecord(work).data, status=201)


class RepairDetailView(DispatchView):
    @extend_schema(responses=RepairRecord)
    def get(self, request, repair_id):
        work = get_object_or_404(RepairWork, pk=repair_id)
        return Response(RepairRecord(work).data)

    @extend_schema(request=RepairBody, responses=RepairRecord)
    def patch(self, request, repair_id):
        values = read(RepairBody, request.data, partial=True)
        values.update(read(VersionBody, request.data))
        work = save_repair(values, repair_id=repair_id, actor=request.user)
        return Response(RepairRecord(work).data)


class ReprocessRepairView(DispatchView):
    @extend_schema(request=VersionBody, responses=RepairRecord)
    def post(self, request, repair_id):
        version = read(VersionBody, request.data)["version"]
        return Response(
            RepairRecord(reprocess_repair(repair_id, version, request.user)).data
        )
