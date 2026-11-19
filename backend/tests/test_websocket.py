import json
from asyncio import sleep
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from asgiref.sync import async_to_sync
from asgiref.testing import ApplicationCommunicator
from channels.layers import get_channel_layer
from django.contrib.auth.models import User
from django.test import Client


def connect(application, origin, cookie):
    headers = [(b"origin", origin.encode())]
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    return ApplicationCommunicator(
        application,
        {
            "type": "websocket",
            "path": "/ws/dispatch/",
            "headers": headers,
            "query_string": b"",
            "subprotocols": [],
        },
    )


@pytest.mark.django_db(transaction=True)
def test_websocket_origin_role_and_session_revocation(settings):
    from channels.db import database_sync_to_async
    from django.contrib.sessions.models import Session

    from dispatch.consumer import DISPATCH_GROUP

    settings.ALLOWED_HOSTS = ["testserver"]
    settings.CHANNEL_LAYERS = {
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    }
    from config.asgi import application

    staff = Client()
    staff.force_login(User.objects.create_superuser("ws-admin"))
    reader = Client()
    reader.force_login(User.objects.create_user("ws-reader"))
    session_key = staff.cookies["sessionid"].value
    staff_cookie = f"sessionid={session_key}"
    reader_cookie = f"sessionid={reader.cookies['sessionid'].value}"
    payload = {
        "event_id": str(uuid4()),
        "entity_id": str(uuid4()),
        "entity_type": "report",
        "version": 2,
        "occurred_at": datetime.now(UTC).isoformat(),
    }

    async def scenario():
        for origin, cookie in (
            ("http://example.test", staff_cookie),
            ("http://testserver", None),
            ("http://testserver", reader_cookie),
        ):
            denied = connect(application, origin, cookie)
            await denied.send_input({"type": "websocket.connect"})
            assert (await denied.receive_output())["type"] == "websocket.close"
            await denied.send_input({"type": "websocket.disconnect", "code": 1000})
            await denied.wait()

        socket = connect(application, "http://testserver", staff_cookie)
        await socket.send_input({"type": "websocket.connect"})
        assert (await socket.receive_output())["type"] == "websocket.accept"
        layer = get_channel_layer()
        await layer.group_send(
            DISPATCH_GROUP, {"type": "entity.changed", "payload": payload}
        )
        message = await socket.receive_output()
        assert json.loads(message["text"]) == payload

        await database_sync_to_async(
            Session.objects.filter(session_key=session_key).delete
        )()
        await layer.group_send(
            DISPATCH_GROUP, {"type": "entity.changed", "payload": payload}
        )
        assert (await socket.receive_output())["type"] == "websocket.close"
        await socket.send_input({"type": "websocket.disconnect", "code": 1000})
        await socket.wait()

    async_to_sync(scenario)()


@pytest.mark.django_db(transaction=True)
def test_websocket_receives_after_redis_idle(settings):
    from dispatch.consumer import DISPATCH_GROUP

    settings.ALLOWED_HOSTS = ["testserver"]
    layer_settings = settings.CHANNEL_LAYERS["default"]
    settings.CHANNEL_LAYERS = {
        "default": {
            **layer_settings,
            "CONFIG": {
                **layer_settings["CONFIG"],
                "prefix": f"heat-ws-test:{uuid4()}:",
            },
        }
    }
    from config.asgi import application

    staff = Client()
    staff.force_login(User.objects.create_superuser("ws-idle-admin"))
    cookie = f"sessionid={staff.cookies['sessionid'].value}"
    payload = {
        "event_id": str(uuid4()),
        "entity_id": str(uuid4()),
        "entity_type": "repair",
        "version": 2,
        "occurred_at": datetime.now(UTC).isoformat(),
    }

    async def scenario():
        layer = get_channel_layer()
        socket = connect(application, "http://testserver", cookie)
        try:
            await socket.send_input({"type": "websocket.connect"})
            assert (await socket.receive_output())["type"] == "websocket.accept"

            await sleep(5.5)

            await layer.group_send(
                DISPATCH_GROUP, {"type": "entity.changed", "payload": payload}
            )
            message = await socket.receive_output()
            assert json.loads(message["text"]) == payload
            await socket.send_input({"type": "websocket.disconnect", "code": 1000})
            await socket.wait()
        finally:
            socket.stop(exceptions=False)
            await layer.flush()

    async_to_sync(scenario)()
