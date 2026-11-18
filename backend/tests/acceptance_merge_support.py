import pytest
from django.test import Client

from catalog.models import (
    Building,
    BuildingService,
    ServiceZone,
    ServiceZoneAdjacency,
    SocialFacility,
)
from dispatch.merge import merge_incidents
from dispatch.models import Incident
from reports.models import Report
from reports.processing import process_report

pytestmark = pytest.mark.django_db


def groups(demo, send_report):
    first_zone = demo[0].services.get(service="HEATING").zone
    neighbor = ServiceZone.objects.create(
        district=first_zone.district,
        code="С-2",
        geometry={
            "type": "Polygon",
            "coordinates": [
                [[51, 53], [52, 53], [52, 54], [51, 54], [51, 53]],
            ],
        },
    )
    ServiceZoneAdjacency.objects.create(first_zone=first_zone, second_zone=neighbor)
    homes = [
        Building.objects.create(
            district=neighbor.district,
            street="Смежная",
            number=str(number),
            longitude=51.5,
            latitude=53.5,
        )
        for number in (1, 2)
    ]
    for home in homes:
        for service in ("HEATING", "HOT_WATER"):
            BuildingService.objects.create(
                building=home, zone=neighbor, service=service
            )
    SocialFacility.objects.create(type="HOSPITAL", name="Больница", building=homes[0])
    clients = [Client(enforce_csrf_checks=True) for _ in range(3)]
    for prefix, buildings in (("target", demo), ("source", homes)):
        for index, (home, client) in enumerate(
            zip((buildings[0], buildings[1], buildings[0]), clients)
        ):
            send_report(home, f"{prefix}-{index}", client)
        for report in Report.objects.order_by("received_at"):
            process_report(report.pk, report.processing_revision)
    return (
        Incident.objects.get(zone=neighbor),
        Incident.objects.get(zone=first_zone),
        homes,
    )


def merge(source, target, actor=None):
    return merge_incidents(
        source.pk, target.pk, source.version, target.version, "Общая проблема", actor
    )
