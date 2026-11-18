import re

from django.conf import settings
from django.http import Http404
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response

from catalog.models import Building
from catalog.selectors import building_service, search_addresses
from config.api import ApiView, no_store, read
from config.errors import ApiFailure

from .intake import client_ip
from .models import Report, ReporterSession
from .presentation import building_status, report_status
from .serializers import (
    AddressResponse,
    BuildingStatus,
    ReportBody,
    ReporterSessionResponse,
    ReportStatus,
    ServiceParam,
)
from .submission import submit_report
from .tokens import (
    REPORTER_COOKIE,
    REPORTER_LIFETIME,
    reporter_id,
    reporter_token,
    status_report_id,
)


def issue_session(request, response):
    pk = reporter_id(request)
    if pk is not None and ReporterSession.objects.filter(pk=pk).exists():
        return response
    session = ReporterSession.objects.create()
    response.set_cookie(
        REPORTER_COOKIE,
        reporter_token(session.pk),
        max_age=int(REPORTER_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="Lax",
    )
    return response


class PublicView(ApiView):
    authentication_classes = []

    def finalize_response(self, request, response, *args, **kwargs):
        return no_store(super().finalize_response(request, response, *args, **kwargs))


class SessionView(PublicView):
    @extend_schema(responses=ReporterSessionResponse)
    def get(self, request):
        return issue_session(
            request, no_store(Response({"csrf_token": get_token(request)}))
        )


class AddressView(PublicView):
    @extend_schema(
        parameters=[OpenApiParameter("q", str)], responses=AddressResponse(many=True)
    )
    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if len(query) < 2:
            raise ApiFailure(
                "QUERY_TOO_SHORT", message="Введите хотя бы два символа адреса."
            )
        if len(query) > 120:
            raise ApiFailure("QUERY_TOO_LONG", message="Сократите адрес.")
        get_token(request)
        return issue_session(request, no_store(Response(search_addresses(query))))


class BuildingStatusView(PublicView):
    @extend_schema(parameters=[ServiceParam], responses=BuildingStatus)
    def get(self, request, building_id):
        if (
            building_id > 2**63 - 1
            or not Building.objects.filter(pk=building_id).exists()
        ):
            raise Http404
        service = read(ServiceParam, request.query_params)["service"]
        if building_service(building_id, service) is None:
            raise ApiFailure(
                "SERVICE_UNSUPPORTED", message="Выбранная услуга отсутствует у дома."
            )
        return no_store(Response(building_status(building_id, service, timezone.now())))


@method_decorator(csrf_protect, name="dispatch")
class SubmitReportView(PublicView):
    @extend_schema(
        request=ReportBody,
        responses={200: ReportStatus, 201: ReportStatus},
        parameters=[
            OpenApiParameter(
                "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
            )
        ],
    )
    def post(self, request):
        session_id = reporter_id(request)
        if not session_id or not ReporterSession.objects.filter(pk=session_id).exists():
            raise ApiFailure("SESSION_REQUIRED", message="Обновите сессию жителя.")
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[!-~]{1,128}", key):
            raise ApiFailure(
                "IDEMPOTENCY_KEY_REQUIRED", message="Укажите ключ отправки."
            )
        body = read(ReportBody, request.data)
        report, created = submit_report(session_id, key, body, client_ip(request))
        return no_store(
            Response(
                report_status(report, timezone.now()), status=201 if created else 200
            )
        )


class ReportStatusView(PublicView):
    @extend_schema(responses=ReportStatus)
    def get(self, request, token):
        now = timezone.now()
        pk = status_report_id(token) if len(token) <= 200 else None
        report = (
            Report.objects.select_related("completed_repair")
            .filter(pk=pk, expires_at__gt=now)
            .first()
        )
        if report is None:
            raise Http404
        return no_store(Response(report_status(report, now)))
