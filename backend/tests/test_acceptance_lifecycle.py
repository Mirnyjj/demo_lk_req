from datetime import timedelta

import pytest
from acceptance_support import make_incident, process_all
from django.contrib.auth.models import User
from django.utils import timezone

from catalog.models import SocialFacility
from config.errors import ApiFailure
from dispatch.actions import apply_action
from dispatch.models import Incident, IncidentMembership
from dispatch.window import evaluate_windows
from events.models import OutboxEvent
from reports.models import Report
from reports.processing import process_report
from reports.revisions import change_report

pytestmark = pytest.mark.django_db


def test_historical_priority_survives_correction_and_manual_reset(demo, send_report):
    facility = SocialFacility.objects.create(
        type="HOSPITAL", name="Больница", building=demo[0]
    )
    incident = make_incident(demo, send_report)
    assert incident.effective_priority == "P1"
    facility.is_active = False
    facility.save()
    evaluate_windows(now=timezone.now())
    incident.refresh_from_db()
    assert (
        incident.current_auto_priority == "P3" and incident.peak_auto_priority == "P1"
    )
    for priority in ("P3", None):
        incident = apply_action(
            incident.pk,
            "priority",
            {
                "version": incident.version,
                "priority": priority,
                "reason": "Проверка",
            },
            None,
        )
    assert incident.effective_priority == "P1"


def test_closed_reports_never_return_to_new_threshold(demo, send_report):
    incident = make_incident(demo, send_report)
    actor = User.objects.create_user("resolver")
    apply_action(
        incident.pk,
        "resolve",
        {"version": incident.version, "reason": "Проверено"},
        actor,
    )
    old = Report.objects.first()
    with pytest.raises(ApiFailure) as error:
        change_report(old.pk, old.version, actor)
    assert error.value.code == "REPORT_FINALIZED"
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 0
    send_report(demo[1], "new-only-one")
    process_all()
    assert Incident.objects.count() == 1


def test_redelivery_of_successful_revision_has_no_side_effects(demo, send_report):
    make_incident(demo, send_report)
    before = (OutboxEvent.objects.count(), IncidentMembership.objects.count())
    process_all()
    assert (OutboxEvent.objects.count(), IncidentMembership.objects.count()) == before


def test_late_unlinked_report_is_never_automatically_grouped(demo, send_report):
    send_report(demo[0], "late")
    report = Report.objects.get()
    process_report(
        report.pk,
        report.processing_revision,
        now=report.received_at + timedelta(minutes=60),
    )
    report.refresh_from_db()
    assert (
        report.state == "NEEDS_REVIEW" and report.processing_reason == "WINDOW_EXPIRED"
    )
    assert not IncidentMembership.objects.exists()
