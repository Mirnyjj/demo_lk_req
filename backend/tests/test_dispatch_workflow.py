from datetime import timedelta

import pytest
from django.contrib.auth.models import Group, User
from django.test import Client
from django.utils import timezone


@pytest.mark.django_db
def test_group_uses_unique_reporters_latest_house_and_keeps_history_after_window(
    demo, send_report
):
    from dispatch.models import Incident, IncidentMembership
    from dispatch.window import evaluate_windows
    from reports.models import Report
    from reports.processing import process_report

    first, second = demo
    repeat_client, _ = send_report(first, "one")
    send_report(second, "two", repeat_client)
    send_report(second, "three")
    for report in Report.objects.order_by("received_at"):
        process_report(report.pk, report.processing_revision)
    assert not Incident.objects.exists()

    send_report(first, "four")
    report = Report.objects.latest("received_at")
    process_report(report.pk, report.processing_revision)
    incident = Incident.objects.get()
    assert incident.vote_count == 3
    assert sorted(incident.vote_building_ids) == sorted([first.pk, second.pk])
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 4

    evaluate_windows(now=report.received_at + timedelta(minutes=60))
    incident.refresh_from_db()
    assert incident.vote_count == 0
    assert incident.needs_review
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 4


@pytest.mark.django_db
def test_published_repair_finishes_preexisting_report_but_does_not_consume_future_report(
    demo, send_report
):
    from repairs.processing import process_repair
    from repairs.service import save_repair
    from reports.models import Report
    from reports.processing import process_report

    repair = save_repair(
        dict(
            service="HEATING",
            type="PLANNED",
            building_ids=[demo[0].pk],
            description="Работа",
            source="Демо",
        )
    )
    repair = save_repair(
        {"status": "ACTIVE", "version": repair.version}, repair_id=repair.pk
    )
    resident, status_url = send_report(demo[0], "prior")
    report = Report.objects.get()
    finished_at = timezone.now()
    repair = save_repair(
        {
            "status": "COMPLETED",
            "actual_completed_at": finished_at,
            "version": repair.version,
        },
        repair_id=repair.pk,
    )
    process_repair(repair.pk, repair.version)
    report.refresh_from_db()
    process_report(report.pk, report.processing_revision)
    report.refresh_from_db()
    previous = resident.get(
        "/api/v1/public" + status_url.replace("/report/", "/reports/") + "/status"
    )
    assert previous.json()["public_status"] == "WORK_COMPLETED"
    assert report.state == "REPAIR_COMPLETED"
    assert report.completed_repair_id == repair.pk

    send_report(demo[0], "after")
    late = Report.objects.latest("received_at")
    process_report(late.pk, late.processing_revision)
    late.refresh_from_db()
    assert late.state == "WAITING_CLUSTER"


@pytest.mark.django_db
def test_dispatch_requires_role_and_claim_checks_version(demo, send_report):
    from dispatch.models import Incident
    from reports.models import Report
    from reports.processing import process_report

    path = "/api/v1/dispatch/incidents"
    assert Client().get(path).status_code == 401
    unauthorized = Client()
    unauthorized.force_login(User.objects.create_user("reader"))
    assert unauthorized.get(path).status_code == 403

    for index, building in enumerate([demo[0], demo[1], demo[0]]):
        send_report(building, str(index))
    for report in Report.objects.order_by("received_at"):
        process_report(report.pk, report.processing_revision)
    incident = Incident.objects.get()
    group = Group.objects.create(name="dispatchers")
    first_user = User.objects.create_user("first")
    second_user = User.objects.create_user("second")
    first_user.groups.add(group)
    second_user.groups.add(group)
    first, second = Client(), Client()
    first.force_login(first_user)
    second.force_login(second_user)
    data = {"version": incident.version}
    assert (
        first.post(
            f"{path}/{incident.pk}/claim", data, content_type="application/json"
        ).status_code
        == 200
    )
    assert (
        second.post(
            f"{path}/{incident.pk}/claim", data, content_type="application/json"
        ).status_code
        == 409
    )
    incident.refresh_from_db()
    assert incident.assignee_id == first_user.pk
