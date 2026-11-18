from shapely.geometry import box, mapping, shape

from catalog.models import BuildingService, ServiceZone, SocialFacility
from repairs.models import RepairAffectedBuilding


def _zone_filter(filters):
    values = {}
    if "district_id" in filters:
        values["district_id"] = filters["district_id"]
    if "zone_id" in filters:
        values["pk"] = filters["zone_id"]
    if "service" in filters:
        values["building_services__service"] = filters["service"]
    return ServiceZone.objects.filter(**values).distinct()


def _inside(house, bounds):
    west, south, east, north = bounds
    return west <= house.longitude <= east and south <= house.latitude <= north


def house_point(house):
    return {"type": "Point", "coordinates": [house.longitude, house.latitude]}


def add_context(layers, filters, bounds):
    view = box(*bounds)
    zones = _zone_filter(filters)
    for zone in zones.order_by("pk"):
        clipped = shape(zone.geometry).intersection(view)
        if clipped.area:
            layers.add(
                "zones",
                mapping(clipped),
                {
                    "id": zone.pk,
                    "label": zone.code,
                    "code": zone.code,
                    "district_id": zone.district_id,
                },
            )
    assignments = BuildingService.objects.filter(zone__in=zones)
    if "service" in filters:
        assignments = assignments.filter(service=filters["service"])
    for facility in (
        SocialFacility.objects.filter(
            is_active=True, building_id__in=assignments.values("building_id")
        )
        .select_related("building__district")
        .order_by("pk")
    ):
        if _inside(facility.building, bounds):
            layers.add(
                "social_facilities",
                house_point(facility.building),
                {
                    "id": facility.pk,
                    "building_id": facility.building_id,
                    "label": facility.name,
                    "name": facility.name,
                    "type": facility.type,
                },
            )
    covers = RepairAffectedBuilding.objects.filter(
        repair__status__in=["ACTIVE", "SCHEDULED"]
    )
    if "service" in filters:
        covers = covers.filter(repair__service=filters["service"])
    eligible_zones = set(zones.values_list("pk", flat=True))
    for item in (
        covers.select_related("repair", "building__district")
        .prefetch_related("building__services")
        .order_by("pk")
    ):
        house, work = item.building, item.repair
        if not _inside(house, bounds) or not any(
            relation.service == work.service and relation.zone_id in eligible_zones
            for relation in house.services.all()
        ):
            continue
        layers.add(
            "repairs",
            house_point(house),
            {
                "id": item.pk,
                "repair_id": str(work.pk),
                "building_id": house.pk,
                "label": house.label,
                "service": work.service,
                "status": work.status,
            },
        )
