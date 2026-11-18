import pytest
from acceptance_merge_support import groups, merge
from django.contrib.auth.models import User

from config.errors import ApiFailure
from dispatch.actions import apply_action
from dispatch.merge import merge_incidents
from dispatch.models import Incident, IncidentMembership
from reports.models import Report
from reports.processing import process_report
from reports.revisions import change_report

pytestmark = pytest.mark.django_db


def test_merge_deduplicates_session_and_keeps_target_owner_and_manual_priority(
    demo, send_report
):
    source, target, homes = groups(demo, send_report)
    actor = User.objects.create_user("owner")
    target = apply_action(target.pk, "claim", {"version": target.version}, actor)
    target = apply_action(
        target.pk,
        "priority",
        {
            "version": target.version,
            "priority": "P3",
            "reason": "Ручная оценка",
        },
        actor,
    )
    target = merge(source, target, actor)
    source.refresh_from_db()
    assert source.state == "MERGED" and source.target_id == target.pk
    assert target.vote_count == 3
    assert set(target.vote_building_ids) == {home.pk for home in homes}
    assert len(target.active_building_ids) == 4
    assert target.state == "INVESTIGATING" and target.assignee_id == actor.pk
    assert target.peak_auto_priority == "P1" and target.effective_priority == "P3"
    assert target.memberships.filter(ended_at__isnull=True).count() == 6
    assert source.memberships.filter(end_reason="MERGED").count() == 3
    assert not Report.objects.exclude(cluster_excluded_reason__isnull=True).exists()


def test_new_source_zone_signals_cannot_reuse_transferred_votes(demo, send_report):
    source, target, homes = groups(demo, send_report)
    merge(source, target)
    for index, home in enumerate((homes[0], homes[1], homes[0])):
        send_report(home, f"new-source-{index}")
        report = Report.objects.latest("received_at")
        process_report(report.pk, report.processing_revision)
        assert Incident.objects.filter(zone=source.zone, state="OPEN").count() == (
            index == 2
        )
    assert Incident.objects.get(zone=source.zone, state="OPEN").vote_count == 3


def test_reclassifying_moved_report_updates_actual_merge_target(demo, send_report):
    source, target, _ = groups(demo, send_report)
    target = merge(source, target)
    member = target.memberships.filter(
        original_zone=source.zone, ended_at__isnull=True
    ).first()
    report = member.report
    change_report(
        report.pk, report.version, None, service="HOT_WATER", reason="Уточнение услуги"
    )
    report.refresh_from_db()
    process_report(report.pk, report.processing_revision)
    target.refresh_from_db()
    member.refresh_from_db()
    assert member.ended_at is not None and member.end_reason == "RECLASSIFIED"
    assert target.memberships.filter(ended_at__isnull=True).count() == 5
    assert report.memberships.filter(ended_at__isnull=True).count() == 0
    assert Report.objects.get(pk=report.pk).service == "HOT_WATER"


def test_conflicting_merge_version_never_partially_moves_reports(demo, send_report):
    source, target, _ = groups(demo, send_report)
    with pytest.raises(ApiFailure):
        merge_incidents(
            source.pk, target.pk, source.version, target.version + 1, "Причина", None
        )
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 6
    assert source.memberships.filter(ended_at__isnull=True).count() == 3
    assert Incident.objects.filter(state="MERGED").count() == 0
