from django.db import transaction
from shapely.geometry import shape

from .models import Building, BuildingService, District, ServiceZone, normalize_address
from .selectors import address_data


class AddressUnresolved(Exception):
    pass


def district_for_house(house, zones):
    districts = {zone.district for zone in zones}
    named_district = next(
        (
            item
            for item in districts
            if normalize_address(item.name) == normalize_address(house.district)
        ),
        None,
    )
    if named_district is not None:
        return named_district
    if len(districts) == 1:
        return districts.pop()
    if house.district:
        return District.objects.get_or_create(city=house.city, name=house.district)[0]
    raise AddressUnresolved


def attach_services(building, zones):
    pairs = (
        BuildingService.objects.filter(zone__in=zones)
        .values_list("service", "zone_id")
        .distinct()
    )
    by_service = {}
    for service, zone_id in pairs:
        by_service.setdefault(service, []).append(zone_id)
    BuildingService.objects.bulk_create(
        [
            BuildingService(building=building, service=service, zone_id=ids[0])
            for service, ids in by_service.items()
            if len(ids) == 1
        ]
    )


@transaction.atomic
def save_house(house, point):
    existing = (
        Building.objects.select_related("district")
        .prefetch_related("services")
        .filter(normalized_address=house.normalized)
        .first()
    )
    if existing:
        return address_data(existing)
    zones = [
        zone
        for zone in ServiceZone.objects.filter(
            district__city=house.city
        ).select_related("district")
        if shape(zone.geometry).covers(point)
    ]
    district = district_for_house(house, zones)
    building, created = Building.objects.get_or_create(
        normalized_address=house.normalized,
        defaults={
            "district": district,
            "street": house.street,
            "number": house.number,
            "block": house.block,
            "longitude": point.x,
            "latitude": point.y,
        },
    )
    if created:
        attach_services(
            building, [zone for zone in zones if zone.district_id == district.pk]
        )
    return address_data(building)
