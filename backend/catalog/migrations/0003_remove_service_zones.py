from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_alter_buildingservice_service"),
        ("dispatch", "0005_remove_incident_zones"),
        ("reports", "0004_remove_report_zone"),
    ]

    operations = [
        migrations.RemoveIndex("BuildingService", "catalog_bui_zone_id_d0b0a7_idx"),
        migrations.RemoveField("BuildingService", "zone"),
        migrations.DeleteModel("ServiceZoneAdjacency"),
        migrations.DeleteModel("ServiceZone"),
    ]
