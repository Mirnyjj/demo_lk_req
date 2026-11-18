from celery import shared_task

from .window import evaluate_windows


@shared_task(name="dispatch.evaluate_windows")
def evaluate_windows_task():
    evaluate_windows()
