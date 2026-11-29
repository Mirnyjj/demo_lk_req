from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from django.db import connections, transaction

from dispatch.locking import lock_dispatch
from dispatch.models import Incident
from reports.models import Report
from reports.processing import process_report


@pytest.mark.django_db(transaction=True)
def test_new_submission_can_overlap_grouping_for_the_same_resident(
    demo, send_report, monkeypatch
):
    house = demo[0]
    for key in ("vote-one", "vote-two"):
        send_report(house, key)
    for report in Report.objects.all():
        process_report(report.pk, report.processing_revision)
    resident, _ = send_report(house, "vote-three")
    queued = Report.objects.get(state=Report.State.RECEIVED)
    csrf = resident.get("/api/v1/public/session").json()["csrf_token"]
    worker_started, submission_started = Event(), Event()

    def submission_lock():
        submission_started.set()
        lock_dispatch()

    monkeypatch.setattr("reports.submission.lock_dispatch", submission_lock)

    def group_reports():
        try:
            with transaction.atomic():
                lock_dispatch()
                worker_started.set()
                assert submission_started.wait(timeout=10)
                process_report(queued.pk, queued.processing_revision)
        finally:
            connections.close_all()

    def post_report():
        try:
            return resident.post(
                "/api/v1/public/reports",
                {
                    "building_id": house.pk,
                    "description": "Батареи всё ещё холодные",
                    "service": "HEATING",
                },
                content_type="application/json",
                HTTP_X_CSRFTOKEN=csrf,
                HTTP_IDEMPOTENCY_KEY="next-report",
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        grouped = pool.submit(group_reports)
        assert worker_started.wait(timeout=10)
        posted = pool.submit(post_report)
        response = posted.result(timeout=15)
        grouped.result(timeout=15)

    assert response.status_code == 201
    assert (
        Report.objects.filter(reporter_session_id=queued.reporter_session_id).count()
        == 2
    )
    queued.refresh_from_db()
    assert queued.state == Report.State.LINKED_INCIDENT
    assert Incident.objects.get().vote_count == 3
