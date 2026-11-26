import pytest
from acceptance_merge_support import groups, merge
from django.contrib.auth.models import User

from config.errors import ApiFailure
from dispatch.actions import apply_action
from dispatch.merge import merge_incidents
from dispatch.models import Incident, IncidentBucket, IncidentMembership
from reports.models import Report
from reports.processing import process_report
from reports.revisions import change_report

pytestmark = pytest.mark.django_db


def test_merge_deduplicates_session_and_keeps_target_owner_and_manual_priority(
    demo, send_report
):
    source, target = groups(demo, send_report)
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
    assert target.vote_building_ids == [source.building_id]
    assert set(target.active_building_ids) == {source.building_id, target.building_id}
    assert target.state == "INVESTIGATING" and target.assignee_id == actor.pk
    assert target.peak_auto_priority == "P1" and target.effective_priority == "P3"
    assert target.memberships.filter(ended_at__isnull=True).count() == 6
    assert source.memberships.filter(end_reason="MERGED").count() == 3
    assert not Report.objects.exclude(cluster_excluded_reason__isnull=True).exists()


def test_merge_routes_late_source_report_and_frees_address_after_resolution(
    demo, send_report
):
    source, target = groups(demo, send_report)
    target = merge(source, target)
    buckets = IncidentBucket.objects.filter(
        building_id__in=[source.building_id, target.building_id],
        service=target.service,
    )
    assert buckets.count() == 2
    assert set(buckets.values_list("incident_id", flat=True)) == {target.pk}
    send_report(source.building, "late-source")
    late = Report.objects.latest("received_at")
    process_report(late.pk, late.processing_revision)
    assert late.memberships.get(ended_at__isnull=True).incident_id == target.pk
    assert late.memberships.get().original_building_id == source.building_id
    assert Incident.objects.count() == 2

    target.refresh_from_db()
    apply_action(
        target.pk, "resolve", {"version": target.version, "reason": "Проверено"}, None
    )
    assert buckets.filter(incident__isnull=False).count() == 0
    for index in range(3):
        send_report(source.building, f"new-source-{index}")
        report = Report.objects.latest("received_at")
        process_report(report.pk, report.processing_revision)
        assert Incident.objects.filter(
            building=source.building, state="OPEN"
        ).count() == (index == 2)
    reopened = Incident.objects.get(building=source.building, state="OPEN")
    assert reopened.vote_count == 3
    bucket = IncidentBucket.objects.get(
        building=source.building, service=source.service
    )
    assert bucket.incident_id == reopened.pk


def test_reclassifying_moved_report_updates_actual_merge_target(demo, send_report):
    source, target = groups(demo, send_report)
    target = merge(source, target)
    member = target.memberships.filter(
        original_building=source.building, ended_at__isnull=True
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
    source, target = groups(demo, send_report)
    with pytest.raises(ApiFailure):
        merge_incidents(
            source.pk, target.pk, source.version, target.version + 1, "Причина", None
        )
    assert IncidentMembership.objects.filter(ended_at__isnull=True).count() == 6
    assert source.memberships.filter(ended_at__isnull=True).count() == 3
    assert Incident.objects.filter(state="MERGED").count() == 0


def test_merge_rejects_itself_and_a_different_service(demo, send_report):
    source, target = groups(demo, send_report)
    with pytest.raises(ApiFailure) as error:
        merge(source, source)
    assert error.value.code == "INCOMPATIBLE_INCIDENTS"
    for index in range(3):
        send_report(demo[0], f"water-{index}", description="Нет горячей воды")
        report = Report.objects.latest("received_at")
        process_report(report.pk, report.processing_revision)
    water = Incident.objects.get(service="HOT_WATER")
    with pytest.raises(ApiFailure) as error:
        merge(target, water)
    assert error.value.code == "INCOMPATIBLE_INCIDENTS"
    assert Incident.objects.filter(state="OPEN").count() == 3
