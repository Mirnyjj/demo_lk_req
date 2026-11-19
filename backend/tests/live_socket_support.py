from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from channels.layers import get_channel_layer
from django.contrib.auth.models import Group, User
from django.test import Client
from test_websocket import connect


@pytest.fixture
def live_dispatcher(settings):
    settings.ALLOWED_HOSTS = ["testserver"]
    layer = settings.CHANNEL_LAYERS["default"]
    settings.CHANNEL_LAYERS = {
        "default": {
            **layer,
            "CONFIG": {**layer["CONFIG"], "prefix": f"heat-live-test:{uuid4()}:"},
        }
    }
    from config.asgi import application

    staff = User.objects.create_user("live-dispatcher")
    staff.groups.add(Group.objects.create(name="dispatchers"))
    client = Client(enforce_csrf_checks=True)
    client.force_login(staff)

    @asynccontextmanager
    async def socket():
        connection = connect(
            application,
            "http://testserver",
            f"sessionid={client.cookies['sessionid'].value}",
        )
        try:
            await connection.send_input({"type": "websocket.connect"})
            assert (await connection.receive_output())["type"] == "websocket.accept"
            yield connection
        finally:
            if not connection.future.done():
                await connection.send_input(
                    {"type": "websocket.disconnect", "code": 1000}
                )
                await connection.wait()
            connection.stop(exceptions=False)
            await get_channel_layer().flush()

    return client, socket
