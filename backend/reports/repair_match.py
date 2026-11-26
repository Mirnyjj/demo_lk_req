from django.db.models import Exists, OuterRef

from repairs.models import RepairRevision, RepairWork
from repairs.selectors import active_by_building

from .models import Report, ReportRepairLink


def repair_candidates(building_id, service):
    ids = active_by_building([building_id], service)[building_id]
    return list(
        RepairWork.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    )


def current_link(report):
    return report.repair_links.filter(ended_at__isnull=True).first()


def _link_end_reason(link, report):
    repair = link.repair
    if repair.status == "CANCELLED":
        return "REPAIR_CANCELLED"
    if repair.status == "COMPLETED":
        return (
            "REPAIR_COMPLETED"
            if report.received_at <= repair.actual_completed_at
            else "RECEIVED_AFTER_COMPLETION"
        )
    if (
        repair.service != report.service
        or not repair.buildings.filter(pk=report.building_id).exists()
    ):
        return "COVERAGE_REMOVED"
    return "AMBIGUOUS_REPAIR"


def set_repair_link(report, work, now, end_reason=None):
    link = current_link(report)
    if link and work and link.repair_id == work.pk:
        report.matched_repair_id = work.pk
        return
    if link:
        link.ended_at = now
        link.end_reason = end_reason or _link_end_reason(link, report)
        link.save(update_fields=["ended_at", "end_reason"])
    if work:
        ReportRepairLink.objects.create(
            report=report, repair=work, repair_version=work.version, linked_at=now
        )
    report.matched_repair_id = work.pk if work else None


def _covered(data, report):
    return (
        data.get("status") == "ACTIVE"
        and data.get("service") == report.service
        and report.building_id in data.get("building_ids", [])
    )


def completion_candidate(report):
    completion = RepairRevision.objects.filter(
        repair_id=OuterRef("pk"),
        before__status="ACTIVE",
        before__service=report.service,
        after__status="COMPLETED",
    )
    completions = RepairWork.objects.filter(
        Exists(completion),
        status="COMPLETED",
        actual_completed_at__gte=report.received_at,
    )
    if not completions.exists():
        return None, False

    # Evaluate the last version at receipt, including works later cancelled or
    # with changed coverage, and do not infer exposure from current coverage.
    at_receipt = (
        RepairRevision.objects.filter(occurred_at__lte=report.received_at)
        .order_by("repair_id", "-occurred_at", "-version")
        .distinct("repair_id")
    )
    receipt_works = {
        version.repair_id: version
        for version in at_receipt
        if _covered(version.after, report)
    }
    link = current_link(report)
    for work in completions.order_by("pk"):
        existed = work.pk in receipt_works
        linked = link is not None and link.repair_id == work.pk
        if not existed and not linked:
            continue
        if not linked and len(receipt_works) > 1:
            return None, True
        since = link.linked_at if linked else report.received_at
        revisions = work.revisions.filter(occurred_at__gt=since).order_by("version")
        if any(
            revision.after["status"] != "COMPLETED"
            and not _covered(revision.after, report)
            for revision in revisions
        ):
            continue
        completed = revisions.filter(after__status="COMPLETED").first()
        if completed and _covered(completed.before, report):
            return (work, receipt_works.get(work.pk)), False
    return None, False


def apply_completion(report, candidate, now):
    work, revision = candidate
    link = current_link(report)
    if link is None and revision is not None:
        ReportRepairLink.objects.create(
            report=report,
            repair=work,
            repair_version=revision.version,
            linked_at=report.received_at,
            ended_at=now,
            end_reason="REPAIR_COMPLETED",
        )
    set_repair_link(report, None, now, end_reason="REPAIR_COMPLETED")
    report.completed_repair = work
    report.cluster_excluded_reason = "REPAIR_COMPLETED"
    report.state = Report.State.REPAIR_COMPLETED
