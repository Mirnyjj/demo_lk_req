from datetime import datetime

from django.http import Http404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .errors import ApiFailure, convert_error, failure_body


def staff_role(user):
    if user.is_authenticated and user.is_active:
        if user.is_superuser:
            return "ADMIN"
        if user.groups.filter(name="dispatchers").exists():
            return "DISPATCHER"
    return None


def require_staff(user):
    if not user.is_authenticated:
        raise ApiFailure("AUTH_REQUIRED", 401, "Войдите в панель диспетчера.")
    role = staff_role(user)
    if role is None:
        raise ApiFailure("FORBIDDEN", 403, "Доступ запрещён.")
    return role


def user_info(user, role=None):
    result = {
        "id": user.pk,
        "username": user.username,
        "name": user.get_full_name() or user.username,
    }
    result.update({"role": role} if role is not None else {"email": user.email})
    return result


class ApiView(APIView):
    def handle_exception(self, exc):
        failure = convert_error(exc)
        if isinstance(exc, Http404):
            failure = ApiFailure("NOT_FOUND", 404, "Объект не найден.")
        if failure is None and isinstance(exc, APIException):
            failure = ApiFailure(
                str(exc.default_code).upper(), exc.status_code, str(exc.detail)
            )
        if failure is None:
            return super().handle_exception(exc)
        payload = failure_body(
            self.request, failure.code, failure.message, **failure.extra
        )
        response = Response(payload, status=failure.status)
        if failure.status == 429 and "retry_after_seconds" in failure.extra:
            response["Retry-After"] = str(failure.extra["retry_after_seconds"])
        return response


class DispatchView(ApiView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        require_staff(request.user)


class DispatchPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100

    def response(self, request, results, serialize, view):
        page = self.paginate_queryset(results, request, view=view)
        return self.get_paginated_response(serialize(page))


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        parsed = value
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value)
            except ValueError:
                parsed = None
        if not isinstance(parsed, datetime) or timezone.is_naive(parsed):
            raise serializers.ValidationError(
                "Укажите дату и часовой пояс в формате ISO 8601."
            )
        return super().to_internal_value(parsed)


class VersionBody(serializers.Serializer):
    version = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class ReasonBody(VersionBody):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


def read(serializer_class, data, **kwargs):
    serializer = serializer_class(data=data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def check_version(obj, version):
    if obj.version != version:
        raise ApiFailure(
            "VERSION_CONFLICT", 409, "Карточка уже изменилась.", version=obj.version
        )


def no_store(response):
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response
