import os

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response

from config.api import ApiView, no_store, read
from config.errors import ApiFailure

from .address_coverage import AddressUnresolved
from .address_rate_limit import enforce_address_rate_limit
from .address_resolution import (
    InvalidSuggestion,
    resolve_suggestion,
    search_with_provider,
)
from .choices import Service
from .dadata import AddressProviderUnavailable, address_provider
from .selectors import search_addresses


class AddressResponse(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    district = serializers.CharField()
    city = serializers.CharField(required=False)
    street = serializers.CharField(required=False)
    number = serializers.CharField(required=False)
    block = serializers.CharField(required=False, allow_blank=True)
    services = serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices)
    )
    coordinates = serializers.ListField(
        child=serializers.FloatField(), min_length=2, max_length=2
    )


class SuggestionResponse(AddressResponse):
    id = serializers.IntegerField(allow_null=True)
    district = serializers.CharField(allow_blank=True)
    services = serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices), required=False
    )
    coordinates = serializers.ListField(
        child=serializers.FloatField(), min_length=2, max_length=2, required=False
    )
    suggestion = serializers.CharField(required=False)


class ResolveBody(serializers.Serializer):
    suggestion = serializers.CharField(max_length=4096)


class MapConfig(serializers.Serializer):
    yandex_api_key = serializers.CharField(allow_blank=True)


def unavailable():
    return ApiFailure(
        "ADDRESS_PROVIDER_UNAVAILABLE", 503, "Поиск адресов временно недоступен."
    )


def find_addresses(query, external):
    try:
        return (
            search_with_provider(query, address_provider())
            if external
            else search_addresses(query)
        )
    except AddressProviderUnavailable:
        raise unavailable() from None


class PublicAddressApi(ApiView):
    authentication_classes = []

    def finalize_response(self, request, response, *args, **kwargs):
        return no_store(super().finalize_response(request, response, *args, **kwargs))


@method_decorator(csrf_protect, name="dispatch")
class AddressResolveView(PublicAddressApi):
    @extend_schema(request=ResolveBody, responses=AddressResponse)
    def post(self, request):
        body = read(ResolveBody, request.data)
        enforce_address_rate_limit(request, "resolve")
        try:
            return Response(resolve_suggestion(body["suggestion"], address_provider()))
        except InvalidSuggestion:
            raise ApiFailure(
                "INVALID_ADDRESS_SUGGESTION",
                message="Выберите адрес из новых подсказок.",
            ) from None
        except AddressUnresolved:
            raise ApiFailure(
                "ADDRESS_UNRESOLVED",
                422,
                "Не удалось подтвердить координаты дома. Уточните адрес.",
            ) from None
        except AddressProviderUnavailable:
            raise unavailable() from None


class MapConfigView(PublicAddressApi):
    @extend_schema(responses=MapConfig)
    def get(self, request):
        return Response(
            {"yandex_api_key": os.environ.get("YANDEX_MAPS_API_KEY", "").strip()}
        )
