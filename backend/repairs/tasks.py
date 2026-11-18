from celery import shared_task

from events.execution import run_processing

from .processing import process_repair


@shared_task(bind=True, name="repairs.process")
def process_repair_task(self, repair_id, version):
    return run_processing("repair", repair_id, version, process_repair, self.request.id)
