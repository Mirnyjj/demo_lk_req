from django.utils import timezone

from catalog.choices import Service
from catalog.models import (
    Building,
    BuildingService,
    District,
    ServiceZone,
    SocialFacility,
)
from dispatch.models import IncidentBucket
from repairs.models import RepairWork
from repairs.service import save_repair

from .adjacency import rebuild_adjacency

DEMO_CITY = "Теплогород"
ZONES = {
    "С-1": ("Северный", 50.130, 53.190, 50.145, 53.200),
    "С-2": ("Северный", 50.145, 53.190, 50.160, 53.200),
    "Ю-1": ("Южный", 50.130, 53.180, 50.145, 53.190),
    "Ю-2": ("Южный", 50.145, 53.180, 50.160, 53.190),
}
HOUSES = (
    ("С-1", "Тепловая", "1", 50.134, 53.195),
    ("С-1", "Тепловая", "3", 50.136, 53.195),
    ("С-1", "Тепловая", "5", 50.138, 53.195),
    ("С-1", "Тепловая", "7", 50.140, 53.195),
    ("С-2", "Солнечная", "10", 50.149, 53.19525),
    ("С-2", "Солнечная", "12", 50.149, 53.19975),
    ("С-2", "Солнечная", "15", 50.149, 53.19750),
    ("С-2", "Солнечная", "17", 50.152, 53.196),
    ("Ю-1", "Южная", "1", 50.135, 53.185),
    ("Ю-1", "Южная", "3", 50.137, 53.185),
    ("Ю-1", "Южная", "5", 50.139, 53.185),
    ("Ю-2", "Школьная", "2", 50.149, 53.185),
    ("Ю-2", "Школьная", "4", 50.151, 53.185),
)


def catalog():
    districts = {
        name: District.objects.get_or_create(city=DEMO_CITY, name=name)[0]
        for name in ("Северный", "Южный")
    }
    zones = {}
    for code, (name, west, south, east, north) in ZONES.items():
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [west, south],
                    [east, south],
                    [east, north],
                    [west, north],
                    [west, south],
                ]
            ],
        }
        zones[code], _ = ServiceZone.objects.update_or_create(
            code=code, defaults={"district": districts[name], "geometry": geometry}
        )
        for service in Service.values:
            IncidentBucket.objects.get_or_create(zone=zones[code], service=service)
    houses = {}
    for code, street, number, longitude, latitude in HOUSES:
        zone = zones[code]
        house, _ = Building.objects.update_or_create(
            district=zone.district,
            street=street,
            number=number,
            block="",
            defaults={"longitude": longitude, "latitude": latitude},
        )
        houses[(street, number)] = house
        for service in Service.values:
            BuildingService.objects.update_or_create(
                building=house, service=service, defaults={"zone": zone}
            )
    for kind, label, key in [
        ("HOSPITAL", "Городская больница", ("Солнечная", "15")),
        ("SCHOOL", "Школа № 7", ("Южная", "3")),
    ]:
        SocialFacility.objects.update_or_create(
            type=kind, building=houses[key], defaults={"name": label, "is_active": True}
        )
    rebuild_adjacency()
    return houses


def seed_works(houses, now=None):
    from datetime import timedelta
    from uuid import UUID

    now = now or timezone.now()
    for suffix, number, state, description in [
        (1, "1", "ACTIVE", "Работы на тепловом узле на Тепловой улице"),
        (2, "3", "SCHEDULED", "Плановое обслуживание на Тепловой улице"),
    ]:
        repair_id = UUID(int=suffix)
        if RepairWork.objects.filter(pk=repair_id).exists():
            continue
        work = save_repair(
            {
                "service": "HEATING",
                "type": "PLANNED",
                "description": description,
                "source": "Демонстрационный реестр",
                "building_ids": [houses["Тепловая", number].pk],
            },
            initial_id=repair_id,
            now=now,
        )
        start = (
            now + timedelta(days=1)
            if state == "SCHEDULED"
            else now - timedelta(hours=1)
        )
        save_repair(
            {
                "version": work.version,
                "status": state,
                "planned_start": start,
                "eta": start + timedelta(hours=4),
            },
            repair_id=work.pk,
            now=now,
        )
