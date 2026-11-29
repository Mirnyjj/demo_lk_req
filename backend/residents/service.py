from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser
from django.db import IntegrityError, transaction
from django.utils import timezone

from catalog.models import Building
from catalog.selectors import address_data
from config.errors import ApiFailure
from reports.models import ReporterSession

from .models import ResidentProfile


def username_key(username):
    return AbstractUser.normalize_username(username).casefold()


def account_conflict(error):
    original = error.__cause__
    constraint = getattr(getattr(original, "diag", None), "constraint_name", None)
    if constraint in {"auth_user_username_key", "unique_resident_email"}:
        raise ApiFailure(
            "ACCOUNT_EXISTS",
            409,
            "Имя пользователя или электронная почта уже используются.",
        ) from None
    raise error


def assigned_services(building):
    return sorted(item.service for item in building.services.all())


def profile_data(profile):
    address = address_data(profile.building)
    available = address["services"]
    return {
        "id": profile.pk,
        "username": profile.user.username,
        "full_name": profile.full_name,
        "email": profile.email,
        "account_number": profile.account_number,
        "address": address,
        "services": [item for item in profile.services if item in available],
        "available_services": available,
    }


def get_building(building_id):
    building = (
        Building.objects.select_related("district")
        .prefetch_related("services")
        .filter(pk=building_id)
        .first()
    )
    if building is None:
        raise ApiFailure("BUILDING_NOT_FOUND", message="Выберите дом из справочника.")
    return building


def validate_services(building, services):
    selected = sorted(set(services))
    if not set(selected).issubset(assigned_services(building)):
        raise ApiFailure(
            "SERVICE_UNSUPPORTED", message="Выберите услуги, доступные для этого дома."
        )
    return selected


def register(data):
    building = get_building(data["building_id"])
    services = validate_services(building, data["services"])
    try:
        with transaction.atomic():
            user = get_user_model().objects.create_user(
                username=data["username"], password=data["password"]
            )
            return ResidentProfile.objects.create(
                user=user,
                reporter_session=ReporterSession.objects.create(),
                account_number=f"{user.pk:012d}",
                full_name=data["full_name"],
                email=data["email"],
                building=building,
                services=services,
                consent_version=data["consent_version"],
                consented_at=timezone.now(),
            )
    except IntegrityError as error:
        account_conflict(error)


def update_profile(profile_id, data):
    try:
        with transaction.atomic():
            profile = ResidentProfile.objects.select_for_update().get(pk=profile_id)
            building = get_building(data.get("building_id", profile.building_id))
            selected = (
                set(profile.services) & set(assigned_services(building))
                if building.pk == profile.building_id
                else []
            )
            profile.services = validate_services(
                building, data.get("services", selected)
            )
            profile.building = building
            profile.full_name = data.get("full_name", profile.full_name)
            profile.email = data.get("email", profile.email)
            profile.save(update_fields=["building", "services", "full_name", "email"])
            return profile
    except IntegrityError as error:
        account_conflict(error)
