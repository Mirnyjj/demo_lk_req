from datetime import timedelta

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone


@pytest.mark.django_db
def test_load_seed_preserves_existing_reports_and_reuses_well_formed_archive(
    demo, send_report
):
    from catalog.models import Building
    from events.models import OutboxEvent
    from reports.models import Report

    send_report(demo[0], "keep")
    existing = Report.objects.get()
    queued = OutboxEvent.objects.count()
    call_command("seed_load", buildings=6, reports=24)
    assert Building.objects.count() == 6
    archives = list(Report.objects.exclude(pk=existing.pk).select_related("building"))
    assert len(archives) == 24
    for report in archives:
        assert report.state == "NEEDS_REVIEW"
        assert report.processing_reason == "WINDOW_EXPIRED"
        assert report.processing_revision == report.processed_revision
        assert (
            report.processed_at is not None and report.processed_at > report.received_at
        )
        assert report.received_at < timezone.now() - timedelta(days=30)
        assert report.expires_at < timezone.now()
        assert report.building.services.filter(
            service=report.service, zone_id=report.zone_id
        ).exists()
    call_command("seed_load", buildings=6, reports=24)
    assert OutboxEvent.objects.count() == queued
    assert set(Report.objects.exclude(pk=existing.pk).values_list("pk", flat=True)) == {
        item.pk for item in archives
    }
    with pytest.raises(CommandError):
        call_command("seed_load", buildings=5, reports=24)
    assert Building.objects.count() == 6
    assert Report.objects.filter(pk=existing.pk).exists()
