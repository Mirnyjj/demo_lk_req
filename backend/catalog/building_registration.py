import math

from django.db import transaction
from shapely.geometry import Point, shape

from config.errors import ApiFailure
from dispatch.locking import lock_buckets
from dispatch.models import IncidentBucket
from events.service import audit

from .models import Building, BuildingService, ServiceZone, normalize_address
from .selectors import address_data


@transaction.atomic
def register_building(data, actor):
    lock_buckets()
    zone = (
        ServiceZone.objects.select_for_update(of=("self",), no_key=True)
        .select_related("district")
        .filter(pk=data["zone_id"], district_id=data["district_id"])
        .first()
    )
    if zone is None or normalize_address(zone.district.city) != normalize_address(
        data["city"]
    ):
        raise ApiFailure(
            "INVALID_ADDRESS_ZONE",
            message="Зона должна принадлежать указанному району и городу.",
        )
    point = Point(data["longitude"], data["latitude"])
    if not shape(zone.geometry).covers(point):
        raise ApiFailure(
            "ADDRESS_OUTSIDE_ZONE",
            message="Координаты дома находятся вне выбранной зоны.",
        )
    street, number, block = data["street"], data["number"], data["block"]
    normalized = normalize_address(f"{zone.district.city} {street} {number} {block}")
    building, created = Building.objects.select_for_update(no_key=True).get_or_create(
        normalized_address=normalized,
        defaults={
            "district": zone.district,
            "street": street,
            "number": number,
            "block": block,
            "longitude": point.x,
            "latitude": point.y,
        },
    )
    if (
        building.district_id != zone.district_id
        or not math.isclose(building.longitude, point.x, abs_tol=1e-6, rel_tol=0)
        or not math.isclose(building.latitude, point.y, abs_tol=1e-6, rel_tol=0)
        or not shape(zone.geometry).covers(Point(building.longitude, building.latitude))
    ):
        raise ApiFailure(
            "ADDRESS_CONFLICT",
            409,
            "В справочнике уже есть этот адрес с другими координатами или районом.",
        )
    existing = dict(building.services.values_list("service", "zone_id"))
    if any(
        service in existing and existing[service] != zone.pk
        for service in data["services"]
    ):
        raise ApiFailure(
            "ADDRESS_SERVICE_CONFLICT",
            409,
            "Одна из услуг дома уже назначена в другой зоне.",
        )
    added = sorted(set(data["services"]) - existing.keys())
    for service in added:
        IncidentBucket.objects.get_or_create(service=service, zone=zone)
        BuildingService.objects.create(building=building, service=service, zone=zone)
    result = address_data(building)
    if created or added:
        audit(
            "BUILDING_CREATED" if created else "BUILDING_SERVICES_ADDED",
            "building",
            building,
            actor=actor,
            before={"services": sorted(existing)},
            after={**result, "zone_id": zone.pk},
        )
    return {**result, "zone_id": zone.pk}, created
