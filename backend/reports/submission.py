from django.db import transaction
from django.utils import timezone

from catalog.models import Building
from config.errors import ApiFailure
from dispatch.locking import lock_dispatch
from events.models import OutboxEvent
from events.service import enqueue, notify
from residents.access import require_building_service
from residents.models import ResidentProfile

from .classifier import VERSION
from .intake import enforce_rate_limit, lock_ip_rate, resolve_service_choice
from .models import (
    IdempotencyRecord,
    Report,
    ReporterSession,
    ReportReceipt,
)
from .repair_match import repair_candidates, set_repair_link
from .tokens import (
    IDEMPOTENCY_LIFETIME,
    REPORTER_LIFETIME,
    digest,
)


@transaction.atomic
def submit_report(session_id, key, body, address, *, owner_id=None):
    # Serialize submissions without blocking foreign-key checks in processing.
    session = (
        ReporterSession.objects.select_for_update(no_key=True)
        .filter(pk=session_id)
        .first()
    )
    if session is None:
        raise ApiFailure("SESSION_REQUIRED", message="Обновите сессию жителя.")
    now = timezone.now()
    description = body["description"].replace("\r\n", "\n").replace("\r", "\n").strip()
    requested = body.get("service")
    choice = body.get("service_choice_confirmed", False)
    fingerprint = digest([body["building_id"], description, requested, choice])
    old = (
        IdempotencyRecord.objects.select_related("report__completed_repair")
        .filter(reporter_session=session, key=key)
        .first()
    )
    if old and old.expires_at > now:
        if old.request_hash != fingerprint:
            raise ApiFailure(
                "IDEMPOTENCY_CONFLICT",
                409,
                "Этот ключ уже использован для другого сообщения.",
            )
        return old.report, False
    lock_dispatch()
    owner = None
    if owner_id is not None:
        owner = ResidentProfile.objects.select_for_update().get(pk=owner_id)
        require_building_service(owner, body["building_id"], requested)
    building = Building.objects.filter(pk=body["building_id"]).first()
    if not building:
        raise ApiFailure("BUILDING_NOT_FOUND", message="Выберите дом из справочника.")
    if not building.services.exists():
        raise ApiFailure(
            "ADDRESS_NOT_SERVED",
            message="Адрес отсутствует в списке обслуживаемых домов.",
        )
    assignment, mismatch, suggested = resolve_service_choice(
        building,
        description,
        requested,
        choice,
        body.get("confirmation_token"),
        session,
        now,
    )

    ip = lock_ip_rate(address)
    now = timezone.now()
    enforce_rate_limit(session, ip, now)
    report = Report.objects.create(
        building=building,
        reporter_session=session,
        owner=owner,
        description=description,
        explicit_service=requested,
        service=assignment.service if assignment else None,
        symptom=f"HELP_{suggested}" if suggested else "UNKNOWN",
        classification_source="RESIDENT" if requested else "AUTO",
        classifier_version=VERSION,
        service_choice_confirmed=choice,
        service_mismatch=mismatch,
        received_at=now,
        processing_requested_at=now,
        updated_at=now,
        expires_at=now + REPORTER_LIFETIME,
    )
    works = repair_candidates(building.pk, report.service) if assignment else []
    if len(works) == 1:
        set_repair_link(report, works[0], now)
        report.state = Report.State.MATCHED_REPAIR
        report.save(update_fields=["matched_repair", "state"])
    if old:
        old.delete()
    IdempotencyRecord.objects.create(
        reporter_session=session,
        key=key,
        request_hash=fingerprint,
        report=report,
        created_at=now,
        expires_at=now + IDEMPOTENCY_LIFETIME,
    )
    ReportReceipt.objects.create(ip=ip, accepted_at=now)
    enqueue(
        OutboxEvent.Type.PROCESS_REPORT,
        "report",
        report.pk,
        report.processing_revision,
        now,
    )
    notify("report", report, now)
    return report, True
