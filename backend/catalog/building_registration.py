import math
from uuid import UUID

from django.db import transaction

from config.errors import ApiFailure
from dispatch.locking import lock_dispatch
from events.models import OutboxEvent
from events.service import audit, enqueue

from .models import Building, BuildingService, District, normalize_address
from .selectors import address_data


@transaction.atomic
def register_building(data, actor):
    lock_dispatch()
    district = District.objects.filter(pk=data["district_id"]).first()
    if district is None or normalize_address(district.city) != normalize_address(
        data["city"]
    ):
        raise ApiFailure(
            "INVALID_ADDRESS_DISTRICT", message="Выберите район указанного города."
        )
    longitude, latitude = data["longitude"], data["latitude"]
    street, number, block = data["street"], data["number"], data["block"]
    normalized = normalize_address(f"{district.city} {street} {number} {block}")
    building, created = Building.objects.select_for_update(no_key=True).get_or_create(
        normalized_address=normalized,
        defaults={
            "district": district,
            "street": street,
            "number": number,
            "block": block,
            "longitude": longitude,
            "latitude": latitude,
        },
    )
    if (
        building.district_id != district.pk
        or not math.isclose(building.longitude, longitude, abs_tol=1e-6, rel_tol=0)
        or not math.isclose(building.latitude, latitude, abs_tol=1e-6, rel_tol=0)
    ):
        raise ApiFailure(
            "ADDRESS_CONFLICT",
            409,
            "В справочнике уже есть этот адрес с другими координатами или районом.",
        )
    existing = set(building.services.values_list("service", flat=True))
    added = sorted(set(data["services"]) - existing)
    BuildingService.objects.bulk_create(
        [BuildingService(building=building, service=service) for service in added]
    )
    result = address_data(building)
    if created or added:
        change = audit(
            "BUILDING_CREATED" if created else "BUILDING_SERVICES_ADDED",
            "building",
            building,
            actor=actor,
            before={"services": sorted(existing)},
            after=result,
        )
        enqueue(OutboxEvent.Type.ENTITY_CHANGED, "catalog", UUID(int=0), change.pk)
    return result, created
