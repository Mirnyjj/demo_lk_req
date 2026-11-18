import pytest
from acceptance_support import active_work, process_all
from django.test import Client

from dispatch.models import Incident
from repairs.processing import process_repair
from repairs.service import save_repair
from reports.models import Report, ReportRepairLink
from reports.processing import process_report
from reports.revisions import change_report

pytestmark = pytest.mark.django_db


def test_multiple_active_repairs_hide_eta_and_require_review(demo, send_report):
    active_work(demo)
    active_work(demo)
    _, url = send_report(demo[0], "ambiguous")
    process_all()
    report = Report.objects.get()
    assert report.state == "NEEDS_REVIEW"
    assert report.processing_reason == "AMBIGUOUS_REPAIR"
    data = (
        Client()
        .get("/api/v1/public" + url.replace("/report/", "/reports/") + "/status")
        .json()
    )
    assert data["current_work"] == {"kind": "MULTIPLE", "work": None}
    assert data["public_status"] == "WORKS_ACTIVE_UNCERTAIN"
    assert not Incident.objects.exists()


def test_cancelled_work_releases_report_without_claiming_completion(demo, send_report):
    work = active_work(demo)
    send_report(demo[0], "cancel")
    process_all()
    work = save_repair(
        {"status": "CANCELLED", "version": work.version}, repair_id=work.pk
    )
    process_repair(work.pk, work.version)
    process_all()
    report = Report.objects.get()
    assert report.state == "WAITING_CLUSTER"
    assert report.matched_repair_id is None and report.completed_repair_id is None
    assert ReportRepairLink.objects.get().ended_at is not None


def test_removed_house_is_reprocessed_from_old_coverage(demo, send_report):
    work = active_work(demo)
    send_report(demo[0], "remove")
    process_all()
    work = save_repair(
        {"building_ids": [demo[1].pk], "version": work.version}, repair_id=work.pk
    )
    process_repair(work.pk, work.version)
    process_all()
    report = Report.objects.get()
    assert report.state == "WAITING_CLUSTER" and report.matched_repair_id is None
    assert ReportRepairLink.objects.get().end_reason == "COVERAGE_REMOVED"


def test_old_revision_cannot_undo_manual_service(demo, send_report):
    send_report(demo[0], "manual")
    process_all()
    report = Report.objects.get()
    old_revision = report.processing_revision
    change_report(
        report.pk, report.version, None, service="HOT_WATER", reason="Уточнение"
    )
    process_report(report.pk, old_revision)
    report.refresh_from_db()
    assert report.classification_source == "MANUAL" and report.service == "HOT_WATER"
    process_report(report.pk, report.processing_revision)
    report.refresh_from_db()
    assert report.service == "HOT_WATER" and report.state == "WAITING_CLUSTER"
