from catalog.models import BuildingService

from .models import IncidentBucket


def lock_buckets(extra=()):
    # A demo has few pairs. Taking the catalog pairs in a stable order also
    # serializes concurrent changes involving the original zones of merged groups.
    pairs = set(
        BuildingService.objects.order_by().values_list("zone_id", "service").distinct()
    )
    pairs.update(extra)
    stored = set(IncidentBucket.objects.values_list("zone_id", "service"))
    for zone_id, service in sorted(pairs - stored):
        IncidentBucket.objects.get_or_create(zone_id=zone_id, service=service)
    list(IncidentBucket.objects.select_for_update().order_by("zone_id", "service"))
