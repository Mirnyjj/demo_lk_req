from django.utils import timezone

from catalog.choices import Service
from catalog.models import (
    Building,
    BuildingService,
    District,
    SocialFacility,
)
from dispatch.locking import lock_dispatch
from repairs.models import RepairWork
from repairs.service import save_repair

DEMO_CITY = "Теплогород"
HOUSES = (
    ("Северный", "Тепловая", "1", 50.134, 53.195),
    ("Северный", "Тепловая", "3", 50.136, 53.195),
    ("Северный", "Тепловая", "5", 50.138, 53.195),
    ("Северный", "Тепловая", "7", 50.140, 53.195),
    ("Северный", "Солнечная", "10", 50.149, 53.19525),
    ("Северный", "Солнечная", "12", 50.149, 53.19975),
    ("Северный", "Солнечная", "15", 50.149, 53.19750),
    ("Северный", "Солнечная", "17", 50.152, 53.196),
    ("Южный", "Южная", "1", 50.135, 53.185),
    ("Южный", "Южная", "3", 50.137, 53.185),
    ("Южный", "Южная", "5", 50.139, 53.185),
    ("Южный", "Школьная", "2", 50.149, 53.185),
    ("Южный", "Школьная", "4", 50.151, 53.185),
)


def catalog():
    lock_dispatch()
    districts = {
        name: District.objects.get_or_create(city=DEMO_CITY, name=name)[0]
        for name in ("Северный", "Южный")
    }
    houses = {}
    for district, street, number, longitude, latitude in HOUSES:
        house, _ = Building.objects.update_or_create(
            district=districts[district],
            street=street,
            number=number,
            block="",
            defaults={"longitude": longitude, "latitude": latitude},
        )
        houses[(street, number)] = house
        for service in Service.values:
            BuildingService.objects.get_or_create(building=house, service=service)
    for kind, label, key in [
        ("HOSPITAL", "Городская больница", ("Солнечная", "15")),
        ("SCHOOL", "Школа № 7", ("Южная", "3")),
    ]:
        SocialFacility.objects.update_or_create(
            type=kind, building=houses[key], defaults={"name": label, "is_active": True}
        )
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
