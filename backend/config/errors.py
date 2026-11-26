import logging
import time
import uuid

from django.core.exceptions import PermissionDenied, RequestDataTooBig
from django.db import DatabaseError
from django.http import JsonResponse
from rest_framework.exceptions import ValidationError

logger = logging.getLogger("heat.requests")


class ApiFailure(Exception):
    def __init__(self, code, status=400, message="Запрос не выполнен.", **extra):
        super().__init__(code)
        self.code = code
        self.status = status
        self.message = message
        self.extra = extra


def failure_body(request, code, message, **fields):
    return {
        "code": code,
        "message": message,
        "request_id": request.request_id,
        **fields,
    }


def csrf_failure(request, reason=""):
    return JsonResponse(
        failure_body(request, "CSRF_FAILED", "Не удалось проверить запрос."), status=403
    )


def not_found(request, exception):
    return JsonResponse(
        failure_body(request, "NOT_FOUND", "Объект не найден."), status=404
    )


def request_tracking(get_response):
    def middleware(request):
        request.request_id = uuid.uuid4().hex
        started = time.monotonic()
        try:
            response = get_response(request)
        except DatabaseError:
            logger.exception("database_error request_id=%s", request.request_id)
            response = JsonResponse(
                failure_body(request, "UNAVAILABLE", "Сервис временно недоступен."),
                status=503,
            )
        response["X-Request-ID"] = request.request_id
        # Avoid logging paths containing public status tokens or the submitted query.
        match = getattr(request, "resolver_match", None)
        logger.info(
            "request_id=%s route=%s method=%s status=%s duration_ms=%.1f",
            request.request_id,
            match.url_name if match else "-",
            request.method,
            response.status_code,
            (time.monotonic() - started) * 1000,
        )
        return response

    return middleware


def convert_error(exc):
    if isinstance(exc, ApiFailure):
        return exc
    if isinstance(exc, RequestDataTooBig):
        return ApiFailure(
            "REQUEST_TOO_LARGE", 413, "Запрос превышает допустимый размер."
        )
    if isinstance(exc, ValidationError):
        fields = (
            exc.detail
            if isinstance(exc.detail, dict)
            else {"non_field_errors": exc.detail}
        )
        return ApiFailure(
            "VALIDATION_ERROR", message="Проверьте данные запроса.", fields=fields
        )
    if isinstance(exc, DatabaseError):
        logger.exception("database_error")
        return ApiFailure("UNAVAILABLE", 503, "Сервис временно недоступен.")
    if isinstance(exc, PermissionDenied):
        return ApiFailure("FORBIDDEN", 403, "Доступ запрещён.")
    return None
