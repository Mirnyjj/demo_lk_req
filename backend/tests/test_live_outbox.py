import json
from threading import Event
from uuid import uuid4

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from channels.db import database_sync_to_async
from django.db import transaction
from live_socket_support import live_dispatcher as live_dispatcher

from events.models import OutboxEvent
from events.service import enqueue
from reports.models import Report
from reports.tasks import process_report_task

pytestmark = pytest.mark.django_db(transaction=True)


async def receive_change(socket):
    return json.loads((await socket.receive_output(timeout=4))["text"])


def test_worker_delivers_report_update_without_periodic_outbox(
    demo,
    send_report,
    live_dispatcher,
    settings,
):
    send_report(demo[0], "worker-notification")
    report = Report.objects.get()
    OutboxEvent.objects.update(state=OutboxEvent.State.SENT)
    settings.OUTBOX_FAST_DELIVERY = True
    _, connect_socket = live_dispatcher

    async def scenario():
        async with connect_socket() as socket:
            await database_sync_to_async(process_report_task.run)(
                str(report.pk), report.processing_revision
            )
            event = await receive_change(socket)
            assert event["entity_id"] == str(report.pk)
            assert event["entity_type"] == "report"
            assert event["version"] == 2
            await database_sync_to_async(report.refresh_from_db)()
            assert report.state == Report.State.WAITING_CLUSTER

    async_to_sync(scenario)()


def test_http_commit_while_publishing_is_delivered_without_periodic_outbox(
    demo,
    live_dispatcher,
    settings,
    monkeypatch,
):
    from events.delivery import app

    client, connect_socket = live_dispatcher
    csrf = client.get("/api/v1/public/session").json()["csrf_token"]
    settings.OUTBOX_FAST_DELIVERY = True
    sending, release = Event(), Event()

    def publish_to_broker(name, *, args, retry):
        if not sending.is_set():
            sending.set()
            if not release.wait(8):
                raise TimeoutError("test did not release the first publication")

    monkeypatch.setattr(app, "send_task", publish_to_broker)

    def create_repair(house):
        response = client.post(
            "/api/v1/dispatch/repairs",
            {
                "service": "HEATING",
                "type": "EMERGENCY",
                "description": "Устранение утечки",
                "source": "Дежурный",
                "building_ids": [house.pk],
            },
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 201
        return response.json()["id"]

    async def scenario():
        async with connect_socket() as socket:
            try:
                first = await database_sync_to_async(create_repair)(demo[0])
                assert await sync_to_async(sending.wait, thread_sensitive=False)(4)
                second = await database_sync_to_async(create_repair)(demo[1])
            finally:
                release.set()
            events = [await receive_change(socket) for _ in range(2)]
            assert {event["entity_id"] for event in events} == {first, second}

    async_to_sync(scenario)()


def test_committed_outbox_drains_more_than_one_batch(live_dispatcher, settings):
    settings.OUTBOX_FAST_DELIVERY = True
    _, connect_socket = live_dispatcher
    ids = [uuid4() for _ in range(55)]

    @transaction.atomic
    def queue_changes():
        for entity_id in ids:
            enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", entity_id, 1)

    async def scenario():
        async with connect_socket() as socket:
            await database_sync_to_async(queue_changes)()
            actual = {(await receive_change(socket))["entity_id"] for _ in ids}
            assert actual == {str(entity_id) for entity_id in ids}

    async_to_sync(scenario)()


def test_rolled_back_change_is_never_published(live_dispatcher, settings):
    settings.OUTBOX_FAST_DELIVERY = True
    _, connect_socket = live_dispatcher
    discarded, committed = uuid4(), uuid4()

    @transaction.atomic
    def queue_changes():
        with transaction.atomic():
            enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", discarded, 1)
            transaction.set_rollback(True)
        enqueue(OutboxEvent.Type.ENTITY_CHANGED, "report", committed, 1)

    async def scenario():
        async with connect_socket() as socket:
            await database_sync_to_async(queue_changes)()
            assert (await receive_change(socket))["entity_id"] == str(committed)
            assert await socket.receive_nothing(timeout=0.1)

    async_to_sync(scenario)()
    assert not OutboxEvent.objects.filter(entity_id=discarded).exists()
