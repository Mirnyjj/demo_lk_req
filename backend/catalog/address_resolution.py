from dataclasses import dataclass

from django.core import signing
from shapely.geometry import Point

from .address_coverage import AddressUnresolved, save_house
from .dadata import AddressProviderUnavailable
from .models import Building, normalize_address
from .selectors import address_data, search_addresses

SUGGESTION_SALT = "catalog.dadata.address"


class InvalidSuggestion(Exception):
    pass


def value(payload, key, limit):
    text = payload.get(key)
    return (
        text.strip() if isinstance(text, str) and 0 < len(text.strip()) <= limit else ""
    )


@dataclass(frozen=True)
class ProviderHouse:
    raw: dict
    city: str
    street: str
    number: str
    block: str
    district: str
    provider_id: str

    @property
    def normalized(self):
        return normalize_address(
            f"{self.city} {self.street} {self.number} {self.block}"
        )


def provider_house(suggestion, city):
    raw = suggestion.get("data")
    if not isinstance(raw, dict) or str(raw.get("fias_level")) != "8":
        return None
    returned_city = value(raw, "city", 100)
    street = value(raw, "street", 120)
    number = value(raw, "house", 24)
    provider_id = value(raw, "house_fias_id", 64)
    block = value(raw, "block", 24)
    if (
        normalize_address(returned_city) != normalize_address(city)
        or not all((street, number, provider_id))
        or (raw.get("block") and not block)
    ):
        return None
    return ProviderHouse(
        raw, city, street, number, block, value(raw, "city_district", 100), provider_id
    )


def search_with_provider(query, provider):
    local = search_addresses(query)
    capacity = 10 - len(local)
    if not capacity:
        return local
    try:
        suggestions = provider.search(query, count=10)
    except AddressProviderUnavailable:
        if local:
            return local
        raise
    houses = [
        (suggestion, house)
        for suggestion in suggestions
        if (house := provider_house(suggestion, provider.city))
    ]
    existing = (
        Building.objects.select_related("district")
        .prefetch_related("services")
        .filter(normalized_address__in=[house.normalized for _, house in houses])
        .in_bulk(field_name="normalized_address")
    )
    seen_ids = {row["id"] for row in local}
    seen_addresses = set()
    for suggestion, house in houses:
        label = value(suggestion, "value", 300)
        full = value(suggestion, "unrestricted_value", 500)
        if house.normalized in seen_addresses:
            continue
        seen_addresses.add(house.normalized)
        if building := existing.get(house.normalized):
            if building.pk not in seen_ids:
                local.append(address_data(building))
        elif full and label:
            token = signing.dumps([full, house.provider_id], salt=SUGGESTION_SALT)
            local.append(
                {
                    "id": None,
                    "label": label,
                    "district": house.district,
                    "suggestion": token,
                }
            )
        if len(local) == 10:
            break
    return local


def point_at_house(house):
    try:
        longitude = float(house.raw.get("geo_lon"))
        latitude = float(house.raw.get("geo_lat"))
    except (TypeError, ValueError):
        raise AddressUnresolved from None
    if (
        str(house.raw.get("qc_geo")) == "0"
        and -180 <= longitude <= 180
        and -90 <= latitude <= 90
    ):
        return Point(longitude, latitude)
    raise AddressUnresolved


def resolve_suggestion(token, provider):
    try:
        query, provider_id = signing.loads(token, salt=SUGGESTION_SALT, max_age=900)
    except signing.BadSignature:
        raise InvalidSuggestion from None
    suggestions = provider.search(query, count=1)
    house = provider_house(suggestions[0], provider.city) if suggestions else None
    if house is None or house.provider_id != provider_id:
        raise AddressUnresolved
    return save_house(house, point_at_house(house))
