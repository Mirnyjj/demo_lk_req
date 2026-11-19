from django.core.management import CommandError

from .choices import Service
from .models import Building, BuildingService, normalize_address

LOAD_STREET = "Нагрузочная"


def add_load_buildings(anchor_houses, count):
    current = Building.objects.count()
    if current > count:
        raise CommandError(
            f"В справочнике уже {current} домов. Уменьшение набора удалило бы данные."
        )
    if current == count:
        return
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
        anchor = anchor_houses[index % len(anchor_houses)]
        number = str(next_number + index)
        buildings.append(
            Building(
                district=anchor.district,
                street=LOAD_STREET,
                number=number,
                longitude=anchor.longitude,
                latitude=anchor.latitude,
                normalized_address=normalize_address(
                    f"{anchor.district.city} {LOAD_STREET} {number}"
                ),
            )
        )
    Building.objects.bulk_create(buildings, batch_size=500)
    BuildingService.objects.bulk_create(
        [
            BuildingService(building=house, service=service)
            for house in buildings
            for service in Service.values
        ],
        batch_size=500,
    )
