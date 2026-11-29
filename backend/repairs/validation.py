from catalog.models import BuildingService
from config.errors import ApiFailure

TRANSITIONS = {
    "DRAFT": {"DRAFT", "SCHEDULED", "ACTIVE"},
    "SCHEDULED": {"SCHEDULED", "ACTIVE", "CANCELLED"},
    "ACTIVE": {"ACTIVE", "COMPLETED", "CANCELLED"},
}
EDITABLE_FIELDS = (
    "service",
    "type",
    "status",
    "description",
    "source",
    "planned_start",
    "eta",
    "actual_completed_at",
)


def validate_repair(work, building_ids, now):
    if building_ids:
        eligible = BuildingService.objects.filter(
            building_id__in=building_ids, service=work.service
        ).count()
        if eligible != len(building_ids):
            raise ApiFailure(
                "INVALID_COVERAGE",
                message="Выберите услугу, подключённую ко всем затронутым домам.",
            )
    if work.status != "DRAFT" and not building_ids:
        raise ApiFailure(
            "INVALID_COVERAGE", message="Укажите хотя бы один затронутый дом."
        )
    if work.status == "SCHEDULED" and work.planned_start is None:
        raise ApiFailure("PLANNED_START_REQUIRED", message="Укажите плановое начало.")
    if work.eta and work.planned_start and work.eta < work.planned_start:
        raise ApiFailure(
            "INVALID_ETA", message="Срок восстановления предшествует началу работ."
        )
    if work.status == "COMPLETED":
        completed_at = work.actual_completed_at
        if (
            not completed_at
            or not work.activated_at
            or not work.activated_at <= completed_at <= now
        ):
            raise ApiFailure(
                "INVALID_COMPLETION_TIME",
                message="Укажите время завершения между активацией и текущим временем.",
            )
    elif work.actual_completed_at is not None:
        raise ApiFailure(
            "INVALID_COMPLETION_TIME",
            message="Фактическое время указывается при завершении.",
        )
