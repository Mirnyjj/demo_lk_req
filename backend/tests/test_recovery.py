from datetime import timedelta

import pytest
from django.test import override_settings
from django.utils import timezone


@pytest.mark.django_db
def test_waiting_signals_under_new_repair_do_not_create_group(demo, send_report):
    from dispatch.models import Incident
    from repairs.service import save_repair
    from reports.models import Report
    from reports.processing import process_report

    for key in ("first", "second"):
        send_report(demo[0], key)
        report = Report.objects.latest("received_at")
        process_report(report.pk, report.processing_revision)
    repair = save_repair(
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "description": "Работы",
            "source": "Демо",
            "building_ids": [demo[0].pk],
        }
    )
    save_repair({"status": "ACTIVE", "version": repair.version}, repair_id=repair.pk)
    send_report(demo[0], "third")
    report = Report.objects.latest("received_at")
    process_report(report.pk, report.processing_revision)
    report.refresh_from_db()
    assert report.state == "MATCHED_REPAIR"
    assert not Incident.objects.exists()


@pytest.mark.django_db
def test_report_limit_is_enforced_while_broker_is_down_and_replay_keeps_original_link(
    demo, send_report
):
    with override_settings(REPORT_SESSION_LIMIT=1, REDIS_URL="redis://127.0.0.1:1/0"):
        client, status_url = send_report(demo[0], "accepted")
        csrf = client.get("/api/v1/public/session").json()["csrf_token"]
        payload = {
            "building_id": demo[0].pk,
            "description": "Батареи холодные",
            "service": "HEATING",
        }
        url = "/api/v1/public/reports"
        limited = client.post(
            url,
            payload,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_IDEMPOTENCY_KEY="new",
        )
        replay = client.post(
            url,
            payload,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
            HTTP_IDEMPOTENCY_KEY="accepted",
        )
        health = client.get("/api/v1/health/ready")
    assert limited.status_code == 429
    assert replay.status_code == 200
    assert replay.json()["status_url"] == status_url
    assert health.status_code == 200
    assert health.json()["redis"] == "degraded"


@pytest.mark.django_db
def test_five_execution_failures_stop_automatic_reconcile_and_reprocess_gets_new_revision(
    demo, send_report
):
    from config.errors import ApiFailure
    from events.execution import mark_failure
    from events.models import OutboxEvent
    from events.reconcile import reconcile
    from reports.models import Report
    from reports.revisions import change_report

    send_report(demo[0], "error")
    report = Report.objects.get()
    event = OutboxEvent.objects.get(type=OutboxEvent.Type.PROCESS_REPORT)
    at = timezone.now()
    for attempt in range(5):
        mark_failure(
            "report",
            report.pk,
            report.processing_revision,
            now=at + timedelta(seconds=attempt * 90),
        )
    report.refresh_from_db()
    assert report.state == "PROCESSING_FAILED"
    assert report.processing_attempts == 5
    assert report.failed_revision == 1
    OutboxEvent.objects.filter(pk=event.pk).update(state="SENT", sent_at=at)
    reconcile(now=at + timedelta(minutes=10))
    event.refresh_from_db()
    assert event.state == "SENT"
    with pytest.raises(ApiFailure, match="^REPORT_FINALIZED$"):
        Report.objects.filter(pk=report.pk).update(
            cluster_excluded_reason="INCIDENT_RESOLVED"
        )
        change_report(report.pk, report.version, None)
    Report.objects.filter(pk=report.pk).update(cluster_excluded_reason=None)
    restarted = change_report(report.pk, report.version, None)
    assert restarted.processing_revision == 2
    assert restarted.processing_attempts == 0
    assert OutboxEvent.objects.filter(type="PROCESS_REPORT").count() == 2


@pytest.mark.django_db
def test_status_link_expires_at_fixed_boundary(demo, send_report, monkeypatch):
    from reports.models import Report

    client, status_url = send_report(demo[0], "expiry")
    report = Report.objects.get()
    session = client.session
    session.set_expiry(report.expires_at + timedelta(days=1))
    session.save()
    route = "/api/v1/public" + status_url.replace("/report/", "/reports/") + "/status"
    monkeypatch.setattr(
        timezone, "now", lambda: report.expires_at - timedelta(microseconds=1)
    )
    assert client.get(route).status_code == 200
    monkeypatch.setattr(timezone, "now", lambda: report.expires_at)
    assert client.get(route).status_code == 404
