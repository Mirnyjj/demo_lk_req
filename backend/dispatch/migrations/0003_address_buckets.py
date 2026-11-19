import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_alter_buildingservice_service"),
        ("dispatch", "0002_alter_incident_service_alter_incidentbucket_service"),
    ]

    operations = [
        migrations.RemoveConstraint("Incident", "unique_open_incident"),
        migrations.DeleteModel("IncidentBucket"),
        migrations.AddField(
            "Incident",
            "building",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="catalog.building",
            ),
        ),
        migrations.AddField(
            "IncidentMembership",
            "original_building",
            models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="catalog.building",
            ),
        ),
        migrations.CreateModel(
            name="IncidentBucket",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "service",
                    models.CharField(
                        choices=[
                            ("HEATING", "Отопление"),
                            ("HOT_WATER", "Горячая вода"),
                            ("POWER", "Электроэнергия"),
                            ("COLD_WATER", "Холодная вода"),
                            ("WASTEWATER", "Водоотведение"),
                        ],
                        max_length=10,
                    ),
                ),
                (
                    "building",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="catalog.building",
                    ),
                ),
                (
                    "incident",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        to="dispatch.incident",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("building", "service"), name="unique_incident_bucket"
                    ),
                ],
            },
        ),
    ]
