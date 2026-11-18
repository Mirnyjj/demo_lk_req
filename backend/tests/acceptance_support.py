from dispatch.models import Incident
from repairs.service import save_repair
from reports.models import Report
from reports.processing import process_report


def active_work(houses):
    work = save_repair(
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "building_ids": [h.pk for h in houses],
            "description": "Синтетические работы",
            "source": "Приёмка",
        }
    )
    return save_repair({"status": "ACTIVE", "version": work.version}, repair_id=work.pk)


def process_all():
    for report in Report.objects.order_by("received_at", "pk"):
        process_report(report.pk, report.processing_revision)


def make_incident(demo, send_report):
    for index, house in enumerate((demo[0], demo[1], demo[0])):
        send_report(house, f"group-{index}")
    process_all()
    return Incident.objects.get()
