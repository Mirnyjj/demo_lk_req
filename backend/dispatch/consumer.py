import logging
from importlib import import_module
from types import SimpleNamespace

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.conf import settings
from django.contrib.auth import get_user

from config.api import staff_role

DISPATCH_GROUP = "heat.dispatch"
logger = logging.getLogger("heat.websocket")


@database_sync_to_async
def staff_has_access(session_key):
    if not session_key:
        return False
    store = import_module(settings.SESSION_ENGINE).SessionStore(session_key)
    return staff_role(get_user(SimpleNamespace(session=store))) is not None


class DispatchConsumer(AsyncJsonWebsocketConsumer):
    async def _require_access(self):
        if not await staff_has_access(self.scope["session"].session_key):
            await self.close(code=4403)
            return False
        return True

    async def connect(self):
        if not await self._require_access():
            return
        await self.channel_layer.group_add(DISPATCH_GROUP, self.channel_name)
        self.subscribed = True
        logger.info("dispatch_websocket action=connect")
        await self.accept()

    async def disconnect(self, close_code):
        if getattr(self, "subscribed", False):
            await self.channel_layer.group_discard(DISPATCH_GROUP, self.channel_name)
            logger.info("dispatch_websocket action=disconnect code=%s", close_code)

    async def entity_changed(self, event):
        if not await self._require_access():
            return
        # Refresh the expiry for long-lived dispatch screens.
        await self.channel_layer.group_add(DISPATCH_GROUP, self.channel_name)
        await self.send_json(event["payload"])

    async def receive(self, text_data=None, bytes_data=None, **kwargs):
        if text_data is None:
            await self.close(code=1003)
            return
        try:
            content = await self.decode_json(text_data)
        except (ValueError, RecursionError):
            await self.close(code=1007)
            return
        await self.receive_json(content, **kwargs)

    async def receive_json(self, content, **kwargs):
        if content == {"type": "ping"} and await self._require_access():
            await self.channel_layer.group_add(DISPATCH_GROUP, self.channel_name)
            await self.send_json({"type": "pong"})
