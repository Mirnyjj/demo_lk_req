from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.response import Response

from .api import (
    ApiView,
    DispatchView,
    no_store,
    read,
    require_staff,
    staff_role,
    user_info,
)
from .errors import ApiFailure
from .login_rate_limit import clear_login_attempts, reserve_login_attempt


class LoginBody(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        max_length=4096, trim_whitespace=False, write_only=True
    )


class StaffSession(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=["DISPATCHER", "ADMIN"])


@method_decorator(csrf_protect, name="dispatch")
class LoginView(ApiView):
    authentication_classes = []

    @extend_schema(request=LoginBody, responses={200: StaffSession})
    def post(self, request):
        credentials = read(LoginBody, request.data)
        rate_key = reserve_login_attempt(request, credentials["username"])
        user = authenticate(request, **credentials)
        if user is None:
            raise ApiFailure(
                "BAD_CREDENTIALS", 401, "Неверное имя пользователя или пароль."
            )
        clear_login_attempts(rate_key)
        role = require_staff(user)
        login(request, user)
        get_token(request)
        return no_store(Response(user_info(user, role)))


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(DispatchView):
    @extend_schema(request=None, responses={204: OpenApiResponse()})
    def post(self, request):
        logout(request)
        return no_store(Response(status=204))


class MeView(ApiView):
    @extend_schema(responses={200: StaffSession, 204: OpenApiResponse()})
    def get(self, request):
        role = staff_role(request.user)
        if role is None:
            return no_store(Response(status=204))
        return no_store(Response(user_info(request.user, role)))
