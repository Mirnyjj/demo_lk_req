from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response

from config.api import DispatchPagination, read
from config.errors import ApiFailure
from config.login_rate_limit import clear_login_attempts, reserve_login_attempt
from config.session import LoginBody
from reports.models import Report
from reports.tokens import status_token

from .access import NoStoreView, ResidentView, resident_profile
from .serializers import (
    ProfileResponse,
    ProfileUpdate,
    Registration,
    ResidentReportResponse,
)
from .service import profile_data, register, update_profile, username_key


def sign_in(request, profile, status):
    login(request, profile.user)
    get_token(request)
    return Response(profile_data(profile), status=status)


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(NoStoreView):
    @extend_schema(request=Registration, responses={201: ProfileResponse})
    def post(self, request):
        if request.user.is_authenticated:
            raise ApiFailure(
                "ALREADY_AUTHENTICATED", 409, "Выйдите из текущей учётной записи."
            )
        return sign_in(request, register(read(Registration, request.data)), 201)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(NoStoreView):
    authentication_classes = []

    @extend_schema(request=LoginBody, responses=ProfileResponse)
    def post(self, request):
        credentials = read(LoginBody, request.data)
        credentials["username"] = username_key(credentials["username"])
        rate_key = reserve_login_attempt(request, credentials["username"])
        user = authenticate(request, **credentials)
        if user is None:
            raise ApiFailure(
                "BAD_CREDENTIALS", 401, "Неверное имя пользователя или пароль."
            )
        clear_login_attempts(rate_key)
        return sign_in(request, resident_profile(user), 200)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(ResidentView):
    @extend_schema(request=None, responses={204: OpenApiResponse()})
    def post(self, request):
        logout(request)
        return Response(status=204)


class SessionView(NoStoreView):
    @extend_schema(responses={200: ProfileResponse, 204: OpenApiResponse()})
    def get(self, request):
        profile = getattr(request.user, "resident_profile", None)
        if profile is None:
            return Response(status=204)
        return Response(profile_data(profile))


@method_decorator(csrf_protect, name="dispatch")
class ProfileView(ResidentView):
    @extend_schema(responses=ProfileResponse)
    def get(self, request):
        return Response(profile_data(self.profile))

    @extend_schema(request=ProfileUpdate, responses=ProfileResponse)
    def patch(self, request):
        profile = update_profile(self.profile.pk, read(ProfileUpdate, request.data))
        return Response(profile_data(profile))


class ResidentReportsView(ResidentView):
    pagination_class = DispatchPagination

    @extend_schema(responses=ResidentReportResponse(many=True))
    def get(self, request):
        now = timezone.now()
        reports = (
            Report.objects.filter(owner=self.profile)
            .select_related("building__district")
            .order_by("-received_at", "-pk")
        )

        def present(page):
            items = [
                {
                    "id": report.pk,
                    "address": report.building.label,
                    "service": report.service,
                    "description": report.description,
                    "state": report.state,
                    "received_at": report.received_at,
                    "status_url": (
                        f"/report/{status_token(report)}"
                        if report.expires_at > now
                        else None
                    ),
                }
                for report in page
            ]
            return ResidentReportResponse(items, many=True).data

        return self.pagination_class().response(request, reports, present, self)
