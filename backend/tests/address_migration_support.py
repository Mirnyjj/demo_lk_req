from datetime import timedelta

from django.utils import timezone


def seed_legacy_data(apps, alias):
    def rows(app, name):
        return apps.get_model(app, name).objects.using(alias)

    district = rows("catalog", "District").create(city="Город", name="Район")
    zone_geometry = {
        "type": "Polygon",
        "coordinates": [[[49, 52], [51, 52], [51, 54], [49, 54], [49, 52]]],
    }
    zones = [
        rows("catalog", "ServiceZone").create(
            district=district, code=str(code), geometry=zone_geometry
        )
        for code in (1, 2)
    ]
    houses = [
        rows("catalog", "Building").create(
            district=district,
            street="Тепловая",
            number=str(number),
            normalized_address=f"город тепловая {number}",
            longitude=50,
            latitude=53,
        )
        for number in (1, 2, 3)
    ]
    for house, zone in zip(houses, (zones[0], zones[0], zones[1])):
        rows("catalog", "BuildingService").create(
            building=house, zone=zone, service="HEATING"
        )
    repair = rows("repairs", "RepairWork").create(
        service="HEATING",
        type="EMERGENCY",
        status="ACTIVE",
        description="Работы",
    )
    rows("repairs", "RepairAffectedBuilding").create(repair=repair, building=houses[0])
    now = timezone.now()
    incident_fields = {
        "service": "HEATING",
        "first_received_at": now,
        "last_received_at": now,
    }
    target = rows("dispatch", "Incident").create(
        zone=zones[0],
        linked_repair=repair,
        peak_auto_priority="P1",
        manual_priority="P2",
        effective_priority="P2",
        **incident_fields,
    )
    source = rows("dispatch", "Incident").create(
        zone=zones[1],
        target=target,
        state="MERGED",
        **incident_fields,
    )
    successor = rows("dispatch", "Incident").create(zone=zones[1], **incident_fields)
    session = rows("reports", "ReporterSession").create()
    membership_plan = [
        (houses[0], target, zones[0]),
        (houses[1], target, zones[0]),
        (houses[2], target, zones[1]),
        (houses[2], successor, zones[1]),
    ]
    for index, (house, owner, zone) in enumerate(membership_plan):
        report = rows("reports", "Report").create(
            building=house,
            zone=zone,
            reporter_session=session,
            service="HEATING",
            state="LINKED_INCIDENT",
            expires_at=now + timedelta(days=30),
        )
        rows("dispatch", "IncidentMembership").create(
            report=report,
            incident=owner,
            original_zone=zone,
            linked_at=now + timedelta(seconds=index),
        )
        if index == 0:
            rows("reports", "ReportRepairLink").create(
                report=report, repair=repair, repair_version=1
            )
        if index == 2:
            rows("dispatch", "IncidentMembership").create(
                report=report,
                incident=source,
                original_zone=zone,
                ended_at=now,
                end_reason="MERGED",
            )
    rows("events", "AuditEvent").create(
        action="MERGE_INCIDENTS",
        entity_type="incident",
        entity_id=source.pk,
        after={"target_id": str(target.pk)},
    )
    return target.pk, source.pk, successor.pk, [item.pk for item in houses], repair.pk
