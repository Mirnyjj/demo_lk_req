from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from events.execution import run_processing

from .models import IdempotencyRecord, Report, ReportReceipt
from .processing import process_report


@shared_task(bind=True, name="reports.process")
def process_report_task(self, report_id, revision):
    return run_processing(
        "report", report_id, revision, process_report, self.request.id
    )


@shared_task(name="reports.purge_report_text")
def purge_report_text():
    now = timezone.now()
    count = (
        Report.objects.filter(
            received_at__lte=now - timedelta(days=settings.REPORT_RETENTION_DAYS)
        )
        .exclude(description="")
        .update(description="")
    )
    IdempotencyRecord.objects.filter(expires_at__lte=now).delete()
    ReportReceipt.objects.filter(accepted_at__lte=now - timedelta(minutes=10)).delete()
    return count
