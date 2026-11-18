from itertools import combinations

from django.db import transaction
from shapely.geometry import shape

from .models import ServiceZone, ServiceZoneAdjacency, validate_geometry


def shared_boundary(first, second):
    return first.boundary.intersection(second.boundary).length > 0


@transaction.atomic
def rebuild_adjacency():
    zones = list(ServiceZone.objects.select_for_update().order_by("pk"))
    polygons = {}
    for zone in zones:
        validate_geometry(zone.geometry)
        polygons[zone.pk] = shape(zone.geometry)
    desired = {
        (left.pk, right.pk)
        for left, right in combinations(zones, 2)
        if shared_boundary(polygons[left.pk], polygons[right.pk])
    }
    previous = set(
        ServiceZoneAdjacency.objects.values_list("first_zone_id", "second_zone_id")
    )
    for left, right in previous - desired:
        ServiceZoneAdjacency.objects.filter(
            first_zone_id=left, second_zone_id=right
        ).delete()
    ServiceZoneAdjacency.objects.bulk_create(
        [
            ServiceZoneAdjacency(first_zone_id=left, second_zone_id=right)
            for left, right in sorted(desired - previous)
        ]
    )
