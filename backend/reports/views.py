from django.middleware.csrf import get_token
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response

from catalog.address_api import SuggestionResponse, find_addresses
from catalog.address_rate_limit import enforce_address_rate_limit
from config.api import read
from config.errors import ApiFailure
from residents.access import NoStoreView, ResidentView, require_building_service

from .presentation import building_status
from .serializers import BuildingStatus, ReporterSessionResponse, ServiceParam


class PublicView(NoStoreView):
    authentication_classes = []


class SessionView(PublicView):
    @extend_schema(responses=ReporterSessionResponse)
    def get(self, request):
        return Response({"csrf_token": get_token(request)})


class AddressView(PublicView):
    @extend_schema(
        parameters=[
            OpenApiParameter("q", str),
            OpenApiParameter("include_external", str),
        ],
        responses=SuggestionResponse(many=True),
    )
    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if len(query) < 2:
            raise ApiFailure(
                "QUERY_TOO_SHORT", message="Введите хотя бы два символа адреса."
            )
        if len(query) > 120:
            raise ApiFailure("QUERY_TOO_LONG", message="Сократите адрес.")
        external = request.query_params.get("include_external") == "1"
        if external:
            enforce_address_rate_limit(request, "search")
        items = find_addresses(query, external)
        return Response(items)


class BuildingStatusView(ResidentView):
    @extend_schema(parameters=[ServiceParam], responses=BuildingStatus)
    def get(self, request, building_id):
        service = read(ServiceParam, request.query_params)["service"]
        require_building_service(self.profile, building_id, service)
        return Response(building_status(building_id, service, timezone.now()))
