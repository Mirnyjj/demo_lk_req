import json

import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from live_socket_support import live_dispatcher as live_dispatcher

from events.execution import mark_failure
from events.models import OutboxEvent
from repairs.models import RepairWork
from repairs.service import save_repair
from repairs.tasks import process_repair_task


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("terminal_failure", [False, True])
def test_repair_processing_state_publishes_for_the_existing_version(
    demo, live_dispatcher, settings, terminal_failure
):
    work = save_repair(
        {
            "service": "HEATING",
            "type": "EMERGENCY",
            "description": "Устранение утечки",
            "source": "Сводка",
            "building_ids": [demo[0].pk],
        }
    )
    OutboxEvent.objects.update(state=OutboxEvent.State.SENT)
    if terminal_failure:
        RepairWork.objects.filter(pk=work.pk).update(processing_attempts=4)
    settings.OUTBOX_FAST_DELIVERY = True
    client, connect_socket = live_dispatcher

    async def scenario():
        async with connect_socket() as socket:
            if terminal_failure:
                await database_sync_to_async(mark_failure)(
                    "repair", work.pk, work.version
                )
            else:
                await database_sync_to_async(process_repair_task.run)(
                    str(work.pk), work.version
                )
            message = await socket.receive_output(timeout=4)
            event = json.loads(message["text"])
            assert event["entity_type"] == "repair_processing"
            assert event["entity_id"] == str(work.pk)
            assert event["version"] == work.version

            response = await database_sync_to_async(client.get)(
                f"/api/v1/dispatch/repairs/{work.pk}"
            )
            assert response.status_code == 200
            updated = response.json()
            assert updated["version"] == work.version
            assert updated["processed_version"] == (
                0 if terminal_failure else work.version
            )
            assert updated["processing_failed_version"] == (
                work.version if terminal_failure else None
            )

    async_to_sync(scenario)()
