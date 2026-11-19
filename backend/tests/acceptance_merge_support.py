from django.test import Client

from catalog.models import District, SocialFacility
from dispatch.merge import merge_incidents
from dispatch.models import Incident
from reports.models import Report
from reports.processing import process_report


def groups(demo, send_report):
    target_house, source_house = demo
    source_house.district = District.objects.create(
        city=source_house.district.city, name="Удалённый"
    )
    source_house.longitude = 55
    source_house.save()
    SocialFacility.objects.create(
        type="HOSPITAL", name="Больница", building=source_house
    )
    clients = [Client(enforce_csrf_checks=True) for _ in range(3)]
    for prefix, house in (("target", target_house), ("source", source_house)):
        for index, client in enumerate(clients):
            send_report(house, f"{prefix}-{index}", client)
        for report in Report.objects.order_by("received_at"):
            process_report(report.pk, report.processing_revision)
    return (
        Incident.objects.get(building=source_house),
        Incident.objects.get(building=target_house),
    )


def merge(source, target, actor=None):
    return merge_incidents(
        source.pk, target.pk, source.version, target.version, "Общая проблема", actor
    )
