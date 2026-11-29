from .models import Building, BuildingService, normalize_address

ADDRESS_MARKERS = frozenset({"г", "город", "ул", "улица", "д", "дом", "корп", "корпус"})


def address_data(building):
    return {
        "id": building.pk,
        "label": building.label,
        "district": building.district.name,
        "city": building.district.city,
        "street": building.street,
        "number": building.number,
        "block": building.block,
        "services": sorted(item.service for item in building.services.all()),
        "coordinates": [building.longitude, building.latitude],
    }


def search_addresses(query):
    words = [
        word for word in normalize_address(query).split() if word not in ADDRESS_MARKERS
    ]
    if len(query.strip()) < 2 or not words:
        return []
    buildings = Building.objects.select_related("district").prefetch_related("services")
    for word in words:
        buildings = buildings.filter(normalized_address__contains=word)
    return [
        address_data(building)
        for building in buildings.order_by("normalized_address", "pk")[:10]
    ]


def building_service(building_id, service):
    if service is None:
        return None
    return BuildingService.objects.filter(
        building_id=building_id, service=service
    ).first()
