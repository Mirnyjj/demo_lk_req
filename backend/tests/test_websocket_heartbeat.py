import json

import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from django.contrib.sessions.models import Session
from live_socket_support import live_dispatcher as live_dispatcher


@pytest.mark.django_db(transaction=True)
def test_staff_ping_answers_pong_and_closes_after_session_revocation(live_dispatcher):
    client, connect_socket = live_dispatcher
    session_key = client.cookies["sessionid"].value

    async def send_ping(socket):
        await socket.send_input(
            {"type": "websocket.receive", "text": '{"type":"ping"}'}
        )
        return await socket.receive_output()

    async def scenario():
        async with connect_socket() as socket:
            await socket.send_input(
                {"type": "websocket.receive", "text": '{"type":"ping","unexpected":1}'}
            )
            assert await socket.receive_nothing(timeout=0.1)
            reply = await send_ping(socket)
            assert json.loads(reply["text"]) == {"type": "pong"}
            await database_sync_to_async(
                Session.objects.filter(session_key=session_key).delete
            )()
            assert await send_ping(socket) == {"type": "websocket.close", "code": 4403}

    async_to_sync(scenario)()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "frame,close_code",
    [({"text": "{"}, 1007), ({"text": ""}, 1007), ({"bytes": b"ping"}, 1003)],
)
def test_dispatch_socket_closes_cleanly_on_invalid_frame(
    live_dispatcher, frame, close_code
):
    _, connect_socket = live_dispatcher

    async def scenario():
        async with connect_socket() as socket:
            await socket.send_input({"type": "websocket.receive", **frame})
            assert await socket.receive_output() == {
                "type": "websocket.close",
                "code": close_code,
            }

    async_to_sync(scenario)()
