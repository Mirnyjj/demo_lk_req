from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from django.core.management import CommandError
from django.db import transaction
from django.utils import timezone

from dispatch.locking import lock_dispatch
from reports.classifier import VERSION
from reports.models import Report, ReporterSession

from .choices import Service
from .load_buildings import LOAD_STREET, add_load_buildings
from .models import Building, BuildingService

ARCHIVE_NAMESPACE = uuid5(NAMESPACE_URL, "heat-dispatcher.load-archive.v1")
ARCHIVE_SESSION = uuid5(ARCHIVE_NAMESPACE, "session")


def _archive_reports(assignments, count, now):
    session, _ = ReporterSession.objects.get_or_create(
        pk=ARCHIVE_SESSION, defaults={"created_at": now - timedelta(days=500)}
    )
    ids = [uuid5(ARCHIVE_NAMESPACE, str(index)) for index in range(count)]
    existing = {
        item.pk: item
        for item in Report.objects.filter(reporter_session=session).only(
            "id",
            "building_id",
            "service",
            "state",
            "processing_reason",
            "processed_revision",
            "processing_revision",
            "expires_at",
        )
    }
    valid_assignments = {(item.building_id, item.service) for item in assignments}
    if set(existing).difference(ids) or any(
        (item.building_id, item.service) not in valid_assignments
        or item.state != "NEEDS_REVIEW"
        or item.processing_reason != "WINDOW_EXPIRED"
        or item.processed_revision != item.processing_revision
        or item.expires_at >= now
        for item in existing.values()
    ):
        raise CommandError(
            "Существующий архив не соответствует запрошенному нагрузочному набору."
        )

    registered = []
    for index, report_id in enumerate(ids):
        if report_id in existing:
            continue
        assignment = assignments[index % len(assignments)]
        received = now - timedelta(days=45 + index % 365)
        processed = received + timedelta(minutes=61)
        registered.append(
            Report(
                pk=report_id,
                building_id=assignment.building_id,
                reporter_session=session,
                service=assignment.service,
                symptom="HELP_HEATING",
                classification_source="AUTO",
                classifier_version=VERSION,
                state="NEEDS_REVIEW",
                processing_reason="WINDOW_EXPIRED",
                version=2,
                processing_revision=1,
                processed_revision=1,
                processing_attempts=1,
                received_at=received,
                processing_requested_at=received,
                processed_at=processed,
                updated_at=processed,
                expires_at=received + timedelta(days=30),
            )
        )
    Report.objects.bulk_create(registered, batch_size=500)


@transaction.atomic
def seed_load(buildings, reports):
    if buildings < 1 or reports < 1:
        raise CommandError("Размеры наборов должны быть положительными.")
    lock_dispatch()
    anchor_houses = list(
        Building.objects.exclude(street=LOAD_STREET)
        .filter(services__service=Service.HEATING)
        .select_related("district")
        .order_by("pk")
    )
    if not anchor_houses:
        raise CommandError("Сначала подготовьте справочник командой seed_demo.")
    add_load_buildings(anchor_houses, buildings)
    assignments = list(
        BuildingService.objects.filter(service=Service.HEATING).order_by("building_id")
    )
    if not assignments:
        raise CommandError("В справочнике нет домов с отоплением.")
    _archive_reports(assignments, reports, timezone.now())
    if (
        Building.objects.count() != buildings
        or Report.objects.filter(reporter_session_id=ARCHIVE_SESSION).count() != reports
    ):
        raise CommandError("Размер справочника изменился во время подготовки набора.")
