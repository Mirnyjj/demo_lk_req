from django.db.models import Q

from .models import RepairWork

REPAIR_BUILDING_RELATIONS = ("buildings__district", "buildings__services")


def current_works(building_id, service, now):
    if not service:
        return [], None, False
    works = RepairWork.objects.filter(
        buildings=building_id, service=service, status__in=["ACTIVE", "SCHEDULED"]
    )
    active = list(works.filter(status="ACTIVE").order_by("pk")[:2])
    scheduled = works.filter(status="SCHEDULED")
    planned = (
        scheduled.filter(planned_start__gt=now).order_by("planned_start", "pk").first()
    )
    overdue = scheduled.filter(planned_start__lte=now).exists()
    return active, planned, overdue


def active_by_building(building_ids, service):
    result = {building_id: [] for building_id in building_ids}
    entries = (
        RepairWork.objects.filter(
            status=RepairWork.Status.ACTIVE,
            service=service,
            repairaffectedbuilding__building_id__in=building_ids,
        )
        .values_list("repairaffectedbuilding__building_id", "pk")
        .order_by("pk")
    )
    for building_id, repair_id in entries:
        result[building_id].append(repair_id)
    return result


def published_repairs():
    return RepairWork.objects.filter(Q(status="ACTIVE") | Q(status="SCHEDULED"))
