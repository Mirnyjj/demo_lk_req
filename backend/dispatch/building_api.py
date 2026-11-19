from math import isfinite

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response

from catalog.address_api import AddressResponse
from catalog.building_registration import register_building
from catalog.choices import Service
from catalog.models import normalize_address
from config.api import DispatchView, read


def address_part(value):
    if value and not normalize_address(value):
        raise serializers.ValidationError("Укажите часть адреса буквами или цифрами.")


class BuildingBody(serializers.Serializer):
    city = serializers.CharField(max_length=100, validators=[address_part])
    district_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    street = serializers.CharField(max_length=120, validators=[address_part])
    number = serializers.CharField(max_length=24, validators=[address_part])
    block = serializers.CharField(
        max_length=24, allow_blank=True, default="", validators=[address_part]
    )
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    zone_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    services = serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices),
        min_length=1,
        max_length=len(Service),
    )

    def validate(self, attrs):
        if not isfinite(attrs["longitude"]) or not isfinite(attrs["latitude"]):
            raise serializers.ValidationError(
                "Координаты должны быть конечными числами."
            )
        return attrs


class StaffBuilding(AddressResponse):
    zone_id = serializers.IntegerField()


class BuildingsView(DispatchView):
    @extend_schema(
        request=BuildingBody, responses={200: StaffBuilding, 201: StaffBuilding}
    )
    def post(self, request):
        building, created = register_building(
            read(BuildingBody, request.data), request.user
        )
        return Response(building, status=201 if created else 200)
