from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0003_report_owner_alter_report_explicit_service_and_more")
    ]

    operations = [
        migrations.RemoveIndex("Report", "reports_rep_zone_id_532b0b_idx"),
        migrations.RemoveField("Report", "zone"),
    ]
