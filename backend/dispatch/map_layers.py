from collections import defaultdict

from django.conf import settings
from django.db.models import Exists, OuterRef, Q, Subquery
from django.utils import timezone

from catalog.models import Building, BuildingService
from config.errors import ApiFailure
from reports.models import Report

from .models import IncidentMembership, IncidentState
from .selectors import incident_results, report_results

SCALE_MAX = 10


def _report_rows(view, filters, house_ids):
    memberships = IncidentMembership.objects.filter(
        report_id=OuterRef("pk"), ended_at__isnull=True
    )
    if view == "reports":
        reports = report_results(filters)
    else:
        incident_ids = incident_results(filters).order_by().values("pk")
        matching = Q(Exists(memberships.filter(incident_id__in=incident_ids)))
        report_filters = {
            key: value
            for key, value in filters.items()
            if key not in ("state", "priority")
        }
        if (
            filters.get("state", "ALL") in ("ALL", IncidentState.OPEN)
            and "priority" not in filters
        ):
            unlinked = report_results(report_filters).order_by().values("pk")
            matching |= Q(~Exists(memberships), pk__in=unlinked)
        reports = report_results(
            {
                key: value
                for key, value in filters.items()
                if key in ("district_id", "service")
            }
        ).filter(matching)
    return (
        reports.filter(building_id__in=house_ids)
        .exclude(
            state__in=(Report.State.REPAIR_COMPLETED, Report.State.INCIDENT_RESOLVED)
        )
        .annotate(incident_key=Subquery(memberships.values("incident_id")[:1]))
        .order_by("pk")
        .values_list("building_id", "pk", "incident_key")
    )


def map_layers(view, bounds, filters):
    west, south, east, north = bounds
    services = BuildingService.objects.filter(building_id=OuterRef("pk"))
    if "service" in filters:
        services = services.filter(service=filters["service"])
    houses = Building.objects.filter(
        Exists(services),
        longitude__range=(west, east),
        latitude__range=(south, north),
    ).select_related("district")
    if "district_id" in filters:
        houses = houses.filter(district_id=filters["district_id"])
    limit = settings.MAP_OBJECT_LIMIT
    houses = list(houses.order_by("pk")[: limit + 1])
    if len(houses) > limit:
        raise ApiFailure("MAP_TOO_DENSE", message="Приблизьте карту.")
    reports = defaultdict(list)
    incidents = defaultdict(set)
    for building_id, report_id, incident_id in _report_rows(
        view, filters, [house.pk for house in houses]
    ).iterator():
        reports[building_id].append(str(report_id))
        if incident_id is not None:
            incidents[building_id].add(str(incident_id))
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [house.longitude, house.latitude],
            },
            "properties": {
                "id": house.pk,
                "building_id": house.pk,
                "label": house.label,
                "report_count": len(reports[house.pk]),
                "intensity": min(len(reports[house.pk]) / SCALE_MAX, 1),
                "incident_ids": sorted(incidents[house.pk]),
                "report_ids": reports[house.pk],
            },
        }
        for house in houses
    ]
    return {
        "evaluated_at": timezone.now(),
        "filters": {"view": view, "bbox": bounds, **filters},
        "layers": {"heatmap": {"type": "FeatureCollection", "features": features}},
        "scale": {"min": 0, "max": SCALE_MAX},
    }
