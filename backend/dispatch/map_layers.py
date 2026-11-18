from collections import defaultdict

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

from catalog.models import Building
from config.errors import ApiFailure

from .map_context import add_context, house_point
from .models import OPEN_STATES, IncidentMembership
from .selectors import incident_results, report_results


class _Layers:
    def __init__(self):
        self.values = {
            name: [] for name in ("zones", "buildings", "repairs", "social_facilities")
        }
        self.count = 0

    def add(self, layer, geometry, props):
        self.count += 1
        if self.count > settings.MAP_OBJECT_LIMIT:
            raise ApiFailure("MAP_TOO_DENSE", message="Приблизьте карту.")
        self.values[layer].append(
            {"type": "Feature", "geometry": geometry, "properties": props}
        )

    def collections(self):
        return {
            name: {"type": "FeatureCollection", "features": value}
            for name, value in self.values.items()
        }


def _incidents(filters):
    incidents = {item.pk: item for item in incident_results(filters)}
    memberships = (
        IncidentMembership.objects.filter(incident_id__in=incidents)
        .values("incident_id", "report__building_id", "ended_at")
        .annotate(count=Count("pk"))
    )
    markers = defaultdict(list)
    for entry in memberships:
        incident = incidents[entry["incident_id"]]
        building_id = entry["report__building_id"]
        if incident.state in OPEN_STATES and (
            entry["ended_at"] is not None
            or building_id not in incident.active_building_ids
        ):
            continue
        markers[building_id].append((incident, entry["count"]))
    return {
        building_id: {
            "incident_ids": sorted({str(incident.pk) for incident, _ in rows}),
            "report_ids": [],
            "report_count": sum(count for _, count in rows),
            "priority": min(incident.effective_priority for incident, _ in rows),
            "vote_count": sum(
                item.vote_count for item in {incident for incident, _ in rows}
            ),
        }
        for building_id, rows in markers.items()
    }


def _reports(filters):
    houses = defaultdict(list)
    for building_id, report_id in report_results(filters).values_list(
        "building_id", "pk"
    ):
        houses[building_id].append(str(report_id))
    return {
        pk: {
            "incident_ids": [],
            "report_ids": ids,
            "report_count": len(ids),
            "priority": None,
        }
        for pk, ids in houses.items()
    }


def map_layers(view, bounds, filters):
    layers = _Layers()
    markers = _incidents(filters) if view == "incidents" else _reports(filters)
    houses = (
        Building.objects.filter(
            pk__in=markers,
            longitude__range=(bounds[0], bounds[2]),
            latitude__range=(bounds[1], bounds[3]),
        )
        .select_related("district")
        .order_by("pk")
    )
    for house in houses:
        layers.add(
            "buildings",
            house_point(house),
            {
                "building_id": house.pk,
                "id": house.pk,
                "label": house.label,
                **markers[house.pk],
            },
        )
    add_context(layers, filters, bounds)
    return {
        "evaluated_at": timezone.now(),
        "filters": {"view": view, "bbox": bounds, **filters},
        "layers": layers.collections(),
    }
