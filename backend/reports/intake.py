from datetime import timedelta
from ipaddress import ip_address

from django.conf import settings
from django.utils.crypto import salted_hmac

from catalog.selectors import building_service
from config.errors import ApiFailure

from .classifier import classify
from .models import Report, ReportRateLimit, ReportReceipt
from .tokens import confirmation_token, confirmed


def client_ip(request):
    try:
        address = ip_address(request.META.get("REMOTE_ADDR", ""))
        if any(address in network for network in settings.REPORT_TRUSTED_PROXIES):
            address = ip_address(request.META.get("HTTP_X_REAL_IP", str(address)))
        return str(address)
    except ValueError:
        return "unknown"


def lock_ip_rate(address):
    hashed = salted_hmac("heat.report.ip", address, algorithm="sha256").hexdigest()
    row, _ = ReportRateLimit.objects.get_or_create(ip_digest=hashed)
    return ReportRateLimit.objects.select_for_update().get(pk=row.pk)


def resolve_service_choice(
    building, description, requested, choice, token, session, now
):
    suggested = classify(description)
    mismatch = (
        requested is not None and suggested is not None and requested != suggested
    )
    if mismatch and not (
        choice and confirmed(token, building, description, requested, session.pk, now)
    ):
        raise ApiFailure(
            "SERVICE_CONFIRMATION_REQUIRED",
            message="Проверьте выбранную услугу.",
            suggested_service=suggested,
            confirmation_token=confirmation_token(
                building, description, requested, session.pk, now
            ),
        )
    if choice and not mismatch:
        raise ApiFailure(
            "INVALID_CONFIRMATION",
            message="Подтверждение для этого сообщения не требуется.",
        )
    service = requested or suggested
    assignment = building_service(building.pk, service)
    if requested and assignment is None:
        raise ApiFailure(
            "SERVICE_UNSUPPORTED", message="Выбранная услуга отсутствует у дома."
        )
    return assignment, mismatch, suggested


def enforce_rate_limit(session, ip, now):
    lower = now - timedelta(minutes=10)
    if (
        Report.objects.filter(reporter_session=session, received_at__gt=lower).count()
        >= settings.REPORT_SESSION_LIMIT
        or ReportReceipt.objects.filter(ip=ip, accepted_at__gt=lower).count()
        >= settings.REPORT_IP_LIMIT
    ):
        raise ApiFailure(
            "RATE_LIMITED", 429, "Лимит сообщений исчерпан. Повторите позже."
        )
