from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from shapely.geometry import shape

from catalog.models import District, ServiceZone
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
        zones = list(ServiceZone.objects.order_by("code"))
        bounds = [shape(zone.geometry).bounds for zone in zones]
        bbox = (
            [
                min(part[0] for part in bounds),
                min(part[1] for part in bounds),
                max(part[2] for part in bounds),
                max(part[3] for part in bounds),
            ]
            if bounds
            else [-180, -90, 180, 90]
        )
        return Response(
            {
                "districts": list(
                    District.objects.order_by("name").values("id", "name", "city")
                ),
                "zones": [
                    {"id": zone.pk, "code": zone.code, "district_id": zone.district_id}
                    for zone in zones
                ],
                "bbox": bbox,
            }
        )
