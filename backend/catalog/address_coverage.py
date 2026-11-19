from django.db import transaction

from .models import Building, District, normalize_address
from .selectors import address_data


class AddressUnresolved(Exception):
    pass


def district_for_house(house):
    districts = list(District.objects.filter(city=house.city).order_by("pk"))
    if not house.district:
        if len(districts) == 1:
            return districts[0]
        raise AddressUnresolved
    normalized = normalize_address(house.district)
    for district in districts:
        if normalize_address(district.name) == normalized:
            return district
    return District.objects.get_or_create(city=house.city, name=house.district)[0]


@transaction.atomic
def save_house(house, coordinates):
    existing = (
        Building.objects.select_related("district")
        .prefetch_related("services")
        .filter(normalized_address=house.normalized)
        .first()
    )
    if existing:
        return address_data(existing)
    district = district_for_house(house)
    longitude, latitude = coordinates
    building, _ = Building.objects.get_or_create(
        normalized_address=house.normalized,
        defaults={
            "district": district,
            "street": house.street,
            "number": house.number,
            "block": house.block,
            "longitude": longitude,
            "latitude": latitude,
        },
    )
    return address_data(building)
