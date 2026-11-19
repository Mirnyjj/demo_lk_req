import re

from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response

from config.api import read
from config.errors import ApiFailure
from residents.access import NoStoreView, ResidentView

from .intake import client_ip
from .models import Report
from .presentation import report_status
from .serializers import ReportBody, ReportStatus
from .submission import submit_report
from .tokens import reporter_id, status_report_id


@method_decorator(csrf_protect, name="dispatch")
class SubmitReportView(ResidentView):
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
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[!-~]{1,128}", key):
            raise ApiFailure(
                "IDEMPOTENCY_KEY_REQUIRED", message="Укажите ключ отправки."
            )
        body = read(ReportBody, request.data)
        report, created = submit_report(
            self.profile.reporter_session_id,
            key,
            body,
            client_ip(request),
            owner_id=self.profile.pk,
        )
        return Response(
            report_status(report, timezone.now()), status=201 if created else 200
        )


class ReportStatusView(NoStoreView):
    @extend_schema(responses=ReportStatus)
    def get(self, request, token):
        now = timezone.now()
        pk = status_report_id(token) if len(token) <= 200 else None
        if pk is None:
            raise Http404
        owner = getattr(request.user, "resident_profile", None)
        permitted = Q(owner__isnull=True, reporter_session_id=reporter_id(request))
        if owner is not None:
            permitted |= Q(owner=owner)
        report = (
            Report.objects.select_related("completed_repair")
            .filter(permitted, pk=pk, expires_at__gt=now)
            .first()
        )
        if report is None:
            raise Http404
        return Response(report_status(report, now))
