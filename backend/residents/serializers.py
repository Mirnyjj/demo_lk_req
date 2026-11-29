from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from catalog.address_api import AddressResponse
from catalog.choices import Service
from reports.models import Report

from .service import username_key

REGISTRATION_CONSENT_VERSION = "demo-2026-11-28"


def service_list(**kwargs):
    return serializers.ListField(
        child=serializers.ChoiceField(choices=Service.choices),
        max_length=len(Service),
        **kwargs,
    )


class ProfileUpdate(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=180, required=False)
    email = serializers.EmailField(max_length=254, required=False)
    building_id = serializers.IntegerField(
        min_value=1, max_value=2**63 - 1, required=False
    )
    services = service_list(required=False)

    def validate_email(self, email):
        normalized = email.lower()
        if len(normalized) > self.fields["email"].max_length:
            raise serializers.ValidationError("Сократите адрес электронной почты.")
        return normalized


class Registration(ProfileUpdate):
    consent_version = serializers.ChoiceField(
        choices=[REGISTRATION_CONSENT_VERSION],
        error_messages={
            "required": "Подтвердите согласие на обработку персональных данных.",
            "invalid_choice": "Обновите страницу и подтвердите актуальное согласие.",
        },
        write_only=True,
    )
    username = serializers.CharField(
        max_length=150, validators=[UnicodeUsernameValidator()]
    )
    password = serializers.CharField(
        min_length=8, max_length=128, trim_whitespace=False, write_only=True
    )

    def validate_username(self, username):
        normalized = username_key(username)
        if len(normalized) > self.fields["username"].max_length:
            raise serializers.ValidationError("Сократите имя пользователя.")
        UnicodeUsernameValidator()(normalized)
        return normalized

    def validate(self, attrs):
        user = get_user_model()(
            username=attrs["username"],
            email=attrs["email"],
            first_name=attrs["full_name"],
        )
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from None
        return attrs

    def get_fields(self):
        fields = super().get_fields()
        for name in ("full_name", "email", "building_id", "services"):
            fields[name].required = True
        return fields


class ProfileResponse(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    account_number = serializers.CharField()
    address = AddressResponse(allow_null=True)
    services = service_list()
    available_services = service_list()


class ResidentReportResponse(serializers.Serializer):
    id = serializers.UUIDField()
    address = serializers.CharField()
    service = serializers.ChoiceField(choices=Service.choices, allow_null=True)
    description = serializers.CharField(allow_blank=True)
    state = serializers.ChoiceField(choices=Report.State.choices)
    received_at = serializers.DateTimeField()
    status_url = serializers.CharField(allow_null=True)
