from datetime import timedelta

from repairs.selectors import current_works

from .tokens import status_token


def work_card(work, now):
    eta = work.eta
    if work.status == "ACTIVE" and eta is not None and eta <= now:
        eta = None
    return {
        "service": work.service,
        "type": work.type,
        "status": work.status,
        "description": work.description,
        "planned_start": work.planned_start,
        "eta": eta,
        "actual_completed_at": work.actual_completed_at,
        "updated_at": work.updated_at,
    }


def building_status(building_id, service, now):
    active, planned, overdue = current_works(building_id, service, now)
    kind = ["NONE", "SINGLE", "MULTIPLE"][len(active)]
    return {
        "service": service,
        "current_work": {
            "kind": kind,
            "work": work_card(active[0], now) if kind == "SINGLE" else None,
        },
        "planned_work": work_card(planned, now) if planned else None,
        "has_overdue_start": overdue,
        "evaluated_at": now,
    }


def public_text(report, data):
    current = data["current_work"]
    if current["kind"] == "MULTIPLE":
        return (
            "WORKS_ACTIVE_UNCERTAIN",
            "Работы ведутся. Общий срок восстановления уточняется",
        )
    if current["kind"] == "SINGLE":
        work = current["work"]
        if work["eta"] is not None:
            return "WORKS_ACTIVE", "Работы ведутся"
        if data["eta_expired"]:
            return "WORKS_ACTIVE", "Работы продолжаются. Новый срок уточняется"
        return "WORKS_ACTIVE", "Срок восстановления уточняется"
    if report.completed_repair_id:
        return "WORK_COMPLETED", "Связанные работы завершены"
    if report.state == "INCIDENT_RESOLVED":
        return (
            "HANDLING_COMPLETED",
            "Обработка сообщения завершена. Если проблема сохраняется, отправьте новое сообщение",
        )
    if report.service is None or report.processing_reason == "SERVICE_UNSUPPORTED":
        return "SERVICE_UNCLEAR", "Сообщение принято. Услуга уточняется"
    if report.memberships.filter(
        ended_at__isnull=True, incident__state__in=["OPEN", "INVESTIGATING"]
    ).exists():
        return "GROUPED", "Сообщение учтено вместе с другими. Причина уточняется"
    return "RECEIVED", "Сообщение принято. Причина уточняется"


def report_status(report, now):
    active, planned, overdue = current_works(report.building_id, report.service, now)
    single = active[0] if len(active) == 1 else None
    data = {
        "service": report.service,
        "evaluated_at": now,
        "current_work": {
            "kind": ["NONE", "SINGLE", "MULTIPLE"][len(active)],
            "work": work_card(single, now) if single else None,
        },
        "planned_work": work_card(planned, now) if planned else None,
        "has_overdue_start": overdue,
        "eta_expired": bool(single and single.eta is not None and single.eta <= now),
    }
    status, message = public_text(report, data)
    del data["eta_expired"]
    delayed = not report.cluster_excluded_reason and (
        report.state == "PROCESSING_FAILED"
        or (
            report.processing_revision > report.processed_revision
            and now - report.processing_requested_at > timedelta(seconds=30)
        )
    )
    return {
        **data,
        "public_status": status,
        "message": message,
        "completed_work": work_card(report.completed_repair, now)
        | {"service": report.service}
        if report.completed_repair_id
        else None,
        "status_url": f"/report/{status_token(report)}",
        "processing_delayed": bool(delayed),
        "status_updated_at": report.updated_at,
    }
