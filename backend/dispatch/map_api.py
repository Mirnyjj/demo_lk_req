from django.db.models import Max, Min
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import serializers
from rest_framework.response import Response

from catalog.models import Building, District
from config.api import DispatchView, read
from config.errors import ApiFailure

from .map_layers import map_layers
from .selectors import DispatchFilters


class MapFilters(DispatchFilters):
    bbox = serializers.CharField(max_length=150)
    view = serializers.ChoiceField(
        choices=["incidents", "reports"], default="incidents"
    )


class MapView(DispatchView):
    @extend_schema(parameters=[MapFilters], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        filters = read(MapFilters, request.query_params)
        try:
            west, south, east, north = [
                float(part) for part in filters.pop("bbox").split(",")
            ]
            if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
                raise ValueError
        except ValueError as error:
            raise ApiFailure(
                "INVALID_BBOX", message="Укажите bbox в формате west,south,east,north."
            ) from error
        view = filters.pop("view")
        return Response(map_layers(view, (west, south, east, north), filters))


class CatalogView(DispatchView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        bounds = Building.objects.filter(services__isnull=False).aggregate(
            west=Min("longitude"),
            south=Min("latitude"),
            east=Max("longitude"),
            north=Max("latitude"),
        )
        west, south, east, north = bounds.values()
        if west is None:
            west, south, east, north = -180, -90, 180, 90
        if west == east:
            west, east = max(west - 0.005, -180), min(east + 0.005, 180)
        if south == north:
            south, north = max(south - 0.005, -90), min(north + 0.005, 90)
        return Response(
            {
                "districts": list(
                    District.objects.order_by("name").values("id", "name", "city")
                ),
                "bbox": [west, south, east, north],
            }
        )
