from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.contrib.auth.models import User
from django.db import close_old_connections, connections

from config.errors import ApiFailure
from dispatch.actions import apply_action
from dispatch.models import OPEN_STATES, Incident, IncidentBucket, IncidentMembership
from reports.models import Report
from reports.processing import process_report

pytestmark = pytest.mark.django_db(transaction=True)


def concurrently(function, values):
    barrier = Barrier(len(values))

    def run(value):
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            return function(value)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(values)) as pool:
        return list(pool.map(run, values))


def test_simultaneous_threshold_creates_one_incident(demo, send_report):
    for index in range(4):
        send_report(demo[0], f"parallel-{index}")
    reports = list(Report.objects.order_by("received_at"))
    for report in reports[:2]:
        process_report(report.pk, report.processing_revision)
    concurrently(
        lambda report: process_report(report.pk, report.processing_revision),
        reports[2:],
    )
    incident = Incident.objects.get()
    bucket = IncidentBucket.objects.get(building=demo[0], service=incident.service)
    assert bucket.incident_id == incident.pk
    assert bucket.incident.state in OPEN_STATES
    assert bucket.incident.service == bucket.service
    assert incident.vote_count == 4
    assert (
        IncidentMembership.objects.filter(
            incident=incident, ended_at__isnull=True
        ).count()
        == 4
    )


def test_concurrent_claim_has_exactly_one_assignee(demo, send_report):
    for index in range(3):
        send_report(demo[0], f"claim-{index}")
    for report in Report.objects.all():
        process_report(report.pk, report.processing_revision)
    incident = Incident.objects.get()
    users = [
        User.objects.create_user(name) for name in ("operator_one", "operator_two")
    ]

    def claim(actor):
        try:
            apply_action(incident.pk, "claim", {"version": incident.version}, actor)
            return "claimed"
        except ApiFailure:
            return "conflict"

    assert sorted(concurrently(claim, users)) == ["claimed", "conflict"]
    incident.refresh_from_db()
    assert incident.state == "INVESTIGATING"
    assert incident.assignee_id in [user.pk for user in users]


def test_duplicate_worker_delivery_does_not_duplicate_membership(demo, send_report):
    for index in range(3):
        send_report(demo[0], f"redeliver-{index}")
    reports = list(Report.objects.order_by("received_at"))
    for report in reports[:2]:
        process_report(report.pk, report.processing_revision)
    last = reports[-1]
    concurrently(lambda _: process_report(last.pk, last.processing_revision), [1, 2])
    assert Incident.objects.count() == 1
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 3
    assert Incident.objects.get().vote_count == 3
