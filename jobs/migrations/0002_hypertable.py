from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("jobs", "0001_initial")]

    operations = [
        migrations.RunSQL(
            [
                "CREATE EXTENSION IF NOT EXISTS timescaledb",
                "SELECT create_hypertable('jobs_sighting', 'seen_at', migrate_data => true)",
            ],
            reverse_sql=migrations.RunSQL.noop,
        )
    ]
