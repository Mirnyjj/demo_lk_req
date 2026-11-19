from collections import defaultdict

from django.db import migrations
from django.db.models import OuterRef, Subquery


def migrate_incident_addresses(apps, schema_editor):
    database = schema_editor.connection.alias
    incidents = apps.get_model("dispatch", "Incident").objects.using(database)
    memberships = apps.get_model("dispatch", "IncidentMembership").objects.using(
        database
    )
    reports = apps.get_model("reports", "Report").objects.using(database)
    buckets = apps.get_model("dispatch", "IncidentBucket").objects.using(database)
    services = apps.get_model("catalog", "BuildingService").objects.using(database)
    buildings = apps.get_model("catalog", "Building").objects.using(database)

    memberships.update(
        original_building_id=Subquery(
            reports.filter(pk=OuterRef("report_id")).values("building_id")[:1]
        )
    )
    first_building = {}
    current_buildings = defaultdict(set)
    for incident, building, ended_at in (
        memberships.order_by("linked_at", "pk")
        .values_list("incident_id", "original_building_id", "ended_at")
        .iterator()
    ):
        first_building.setdefault(incident, building)
        if ended_at is None:
            current_buildings[incident].add(building)

    opened = []
    for incident in (
        incidents.select_related("zone").order_by("created_at", "pk").iterator()
    ):
        building = first_building.get(incident.pk)
        if building is None:
            building = (
                services.filter(zone_id=incident.zone_id, service=incident.service)
                .order_by("building_id")
                .values_list("building_id", flat=True)
                .first()
            )
        if building is None:
            building = (
                buildings.filter(district_id=incident.zone.district_id)
                .order_by("pk")
                .values_list("pk", flat=True)
                .first()
            )
        if building is None:
            raise RuntimeError(
                f"Incident {incident.pk} has no historical or district building."
            )
        incident.building_id = building
        incident.save(using=database, update_fields=["building"])
        if incident.state in ("OPEN", "INVESTIGATING"):
            opened.append(incident)

    routing = {}
    conflicts = set()
    for incident in opened:
        key = (incident.building_id, incident.service)
        if routing.setdefault(key, incident.pk) != incident.pk:
            conflicts.add(incident.pk)
    for incident in opened:
        for building in sorted(current_buildings[incident.pk]):
            key = (building, incident.service)
            if routing.setdefault(key, incident.pk) != incident.pk:
                conflicts.add(incident.pk)
        if incident.pk in conflicts:
            incident.needs_review = True
            if "ADDRESS_ROUTING_CONFLICT" not in incident.review_reasons:
                incident.review_reasons = [
                    *incident.review_reasons,
                    "ADDRESS_ROUTING_CONFLICT",
                ]
            incident.save(
                using=database, update_fields=["needs_review", "review_reasons"]
            )
    bucket_model = apps.get_model("dispatch", "IncidentBucket")
    buckets.bulk_create(
        [
            bucket_model(building_id=building, service=service, incident_id=incident)
            for (building, service), incident in routing.items()
        ],
        batch_size=1000,
    )


class Migration(migrations.Migration):
    dependencies = [("dispatch", "0003_address_buckets")]

    operations = [migrations.RunPython(migrate_incident_addresses)]
