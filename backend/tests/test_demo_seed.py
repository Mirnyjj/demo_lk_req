from io import StringIO

import pytest
from django.core.management import call_command

from events.delivery import app
from events.models import OutboxEvent


@pytest.mark.django_db(transaction=True)
def test_demo_seed_waits_for_committed_events_before_reporting_success(
    settings, monkeypatch
):
    settings.OUTBOX_FAST_DELIVERY = True
    settings.CHANNEL_LAYERS = {
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    }
    for account in ("DEMO_DISPATCHER1", "DEMO_DISPATCHER2", "DEMO_ADMIN"):
        for field in ("USERNAME", "PASSWORD"):
            monkeypatch.delenv(f"{account}_{field}", raising=False)
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)
    pending_at_completion = []

    class Output(StringIO):
        def write(self, message):
            pending_at_completion.append(
                OutboxEvent.objects.exclude(state=OutboxEvent.State.SENT).count()
            )
            return super().write(message)

    call_command("seed_demo", stdout=Output())

    assert pending_at_completion == [0]
    assert OutboxEvent.objects.filter(
        type=OutboxEvent.Type.PROCESS_REPAIR, state=OutboxEvent.State.SENT
    ).exists()
