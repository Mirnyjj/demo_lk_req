import os
import sys
import time
from collections import Counter
from pathlib import Path


def initialize_database():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()


def dataset_counts() -> dict:
    from catalog.models import Building
    from reports.models import Report

    return {"buildings": Building.objects.count(), "reports": Report.objects.count()}


def wait_for_processing(keys: list[str], timeout: float = 20) -> tuple:
    from reports.models import IdempotencyRecord

    deadline = time.monotonic() + timeout
    while True:
        records = {
            record.key: record.report
            for record in IdempotencyRecord.objects.filter(key__in=keys).select_related(
                "report"
            )
        }
        times = []
        states = []
        for key in keys:
            report = records.get(key)
            ready = (
                report is not None
                and report.processed_revision >= report.processing_revision
                and report.processed_at is not None
            )
            times.append(
                (report.processed_at - report.received_at).total_seconds()
                if ready
                else None
            )
            states.append(report.state if report else "MISSING")
        if all(value is not None for value in times) or time.monotonic() >= deadline:
            return times, dict(Counter(states))
        time.sleep(0.1)
