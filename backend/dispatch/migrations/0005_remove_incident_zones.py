import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("dispatch", "0004_migrate_incident_addresses")]

    operations = [
        migrations.RemoveIndex("IncidentMembership", "dispatch_in_inciden_15fc0d_idx"),
        migrations.RemoveField("IncidentMembership", "original_zone"),
        migrations.RemoveField("Incident", "zone"),
        migrations.AlterField(
            "Incident",
            "building",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="catalog.building"
            ),
        ),
        migrations.AlterField(
            "IncidentMembership",
            "original_building",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="catalog.building"
            ),
        ),
        migrations.AddIndex(
            "IncidentMembership",
            models.Index(
                fields=["incident", "ended_at", "original_building"],
                name="dispatch_in_inciden_5478ce_idx",
            ),
        ),
    ]
