from itertools import islice

from django.db import migrations, models
import django.utils.timezone


def preserve_existing_keys(apps, schema_editor):
    OutboxEvent = apps.get_model("events", "OutboxEvent")
    OutboxEventKey = apps.get_model("events", "OutboxEventKey")
    database = schema_editor.connection.alias
    events = OutboxEvent.objects.using(database).only("event_key", "occurred_at").iterator(
        chunk_size=1000
    )
    while batch := list(islice(events, 1000)):
        OutboxEventKey.objects.using(database).bulk_create(
            [
                OutboxEventKey(event_key=event.event_key, created_at=event.occurred_at)
                for event in batch
            ],
            ignore_conflicts=True,
        )


class Migration(migrations.Migration):
    dependencies = [("events", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="OutboxEventKey",
            fields=[
                (
                    "event_key",
                    models.CharField(max_length=160, primary_key=True, serialize=False),
                ),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
        ),
        migrations.RunPython(preserve_existing_keys, migrations.RunPython.noop),
    ]
