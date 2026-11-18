import math

from catalog.models import SocialFacility


def _meters(first, second):
    first_lat, second_lat = math.radians(first.latitude), math.radians(second.latitude)
    longitude = math.radians(second.longitude - first.longitude)
    latitude = second_lat - first_lat
    value = (
        math.sin(latitude / 2) ** 2
        + math.cos(first_lat) * math.cos(second_lat) * math.sin(longitude / 2) ** 2
    )
    return 6371008.8 * 2 * math.asin(min(1, math.sqrt(value)))


def automatic_priority(active, service, count, vote_houses):
    details = f"Подтверждения: {count}. Дома: {len(vote_houses)}."
    if not active:
        return "P3", [details]
    active_ids = {entry.report.building_id for entry in active}
    zone_ids = {entry.original_zone_id for entry in active}
    facilities = (
        SocialFacility.objects.filter(
            is_active=True,
            building__services__service=service,
            building__services__zone_id__in=zone_ids,
        )
        .select_related("building")
        .prefetch_related("building__services")
    )
    selected = list(facilities)
    hospitals = [item for item in selected if item.type == "HOSPITAL"]
    if any(item.building_id in active_ids for item in hospitals):
        return "P1", ["Больница в числе затронутых домов", details]
    if count >= 10 and len(vote_houses) >= 5:
        return "P1", [details]
    if any(
        item.type == "SCHOOL" and item.building_id in active_ids for item in selected
    ):
        return "P2", ["Школа в числе затронутых домов", details]
    houses_by_zone = {
        (entry.original_zone_id, entry.report.building) for entry in active
    }
    for hospital in hospitals:
        zones = {
            item.zone_id
            for item in hospital.building.services.all()
            if item.service == service
        }
        if any(
            zone_id in zones and _meters(building, hospital.building) <= 300
            for zone_id, building in houses_by_zone
        ):
            return "P2", ["Больница рядом, влияние требует проверки", details]
    if count >= 5 and len(vote_houses) >= 3:
        return "P2", [details]
    return "P3", [details]
