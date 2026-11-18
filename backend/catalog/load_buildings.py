from django.core.management import CommandError
from shapely.geometry import shape

from .choices import Service
from .models import Building, BuildingService, normalize_address

LOAD_STREET = "Нагрузочная"


def add_load_buildings(zones, count):
    current = Building.objects.count()
    if current > count:
        raise CommandError(
            f"В справочнике уже {current} домов. Уменьшение набора удалило бы данные."
        )
    if current == count:
        return
    point_by_zone = {
        zone.pk: shape(zone.geometry).representative_point() for zone in zones
    }
    next_number = 1 + max(
        (
            int(value)
            for value in Building.objects.filter(street=LOAD_STREET).values_list(
                "number", flat=True
            )
            if value.isdecimal()
        ),
        default=0,
    )
    buildings = []
    for index in range(count - current):
        zone = zones[index % len(zones)]
        point = point_by_zone[zone.pk]
        number = str(next_number + index)
        buildings.append(
            Building(
                district=zone.district,
                street=LOAD_STREET,
                number=number,
                longitude=point.x,
                latitude=point.y,
                normalized_address=normalize_address(
                    f"{zone.district.city} {LOAD_STREET} {number}"
                ),
            )
        )
    Building.objects.bulk_create(buildings, batch_size=500)
    BuildingService.objects.bulk_create(
        [
            BuildingService(
                building=house, service=service, zone=zones[index % len(zones)]
            )
            for index, house in enumerate(buildings)
            for service in Service.values
        ],
        batch_size=500,
    )
