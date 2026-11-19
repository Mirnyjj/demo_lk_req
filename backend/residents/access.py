from rest_framework.response import Response

from config.api import ApiView, no_store
from config.errors import ApiFailure

from .models import ResidentProfile


def resident_profile(user):
    if not user.is_authenticated:
        raise ApiFailure("AUTH_REQUIRED", 401, "Войдите в личный кабинет жителя.")
    profile = getattr(user, "resident_profile", None)
    if profile is None:
        raise ApiFailure("RESIDENT_REQUIRED", 403, "Нужна учётная запись жителя.")
    return profile


def require_building_service(profile, building_id, service):
    if service is None:
        raise ApiFailure("SERVICE_REQUIRED", message="Выберите подключённую услугу.")
    if building_id != profile.building_id:
        raise ApiFailure("RESIDENT_ADDRESS_REQUIRED", 403, "Выберите адрес из профиля.")
    if not profile.building.services.exists():
        raise ApiFailure(
            "ADDRESS_NOT_SERVED",
            message="Адрес отсутствует в списке обслуживаемых домов.",
        )
    if (
        service not in profile.services
        or not profile.building.services.filter(service=service).exists()
    ):
        raise ApiFailure(
            "RESIDENT_SERVICE_REQUIRED", 403, "Выберите подключённую услугу из профиля."
        )


class NoStoreView(ApiView):
    def finalize_response(self, request, response, *args, **kwargs):
        response: Response = super().finalize_response(
            request, response, *args, **kwargs
        )
        return no_store(response)


class ResidentView(NoStoreView):
    profile: ResidentProfile

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.profile = resident_profile(request.user)
