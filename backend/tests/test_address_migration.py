from uuid import uuid4

import pytest
from address_migration_support import seed_legacy_data
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor


@pytest.fixture
def migration_database():
    alias = "legacy_addresses"
    name = f"test_address_migration_{uuid4().hex}"
    quoted_name = connection.ops.quote_name(name)
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE DATABASE {quoted_name}")
    database = connection.copy(alias=alias)
    database.settings_dict["NAME"] = name
    try:
        database.ensure_connection()
        connections.databases[alias] = database.settings_dict
        connections[alias] = database
        yield database
    finally:
        database.close()
        if alias in connections:
            del connections[alias]
            del connections.databases[alias]
        with connection.cursor() as cursor:
            cursor.execute(f"DROP DATABASE {quoted_name}")


@pytest.mark.django_db(transaction=True)
def test_legacy_multi_house_merge_and_conflicting_open_address_survive(
    migration_database,
):
    database = migration_database
    alias = database.alias
    old_targets = [
        ("catalog", "0002_alter_buildingservice_service"),
        ("dispatch", "0002_alter_incident_service_alter_incidentbucket_service"),
        ("reports", "0003_report_owner_alter_report_explicit_service_and_more"),
        ("events", "0001_initial"),
        ("repairs", "0002_alter_repairwork_service"),
    ]
    old = MigrationExecutor(database)
    old.migrate(old_targets)
    target, source, successor, houses, repair = seed_legacy_data(
        old.loader.project_state(old_targets).apps, alias
    )

    current = MigrationExecutor(database)
    new_targets = current.loader.graph.leaf_nodes()
    current.migrate(new_targets)
    apps = current.loader.project_state(new_targets).apps

    def rows(app, name):
        return apps.get_model(app, name).objects.using(alias)

    incident = rows("dispatch", "Incident").get(pk=target)
    assert incident.building_id == houses[0]
    assert incident.linked_repair_id == repair
    assert (
        incident.peak_auto_priority,
        incident.manual_priority,
        incident.effective_priority,
    ) == ("P1", "P2", "P2")
    assert incident.needs_review
    assert "ADDRESS_ROUTING_CONFLICT" in incident.review_reasons
    assert rows("dispatch", "Incident").get(pk=source).target_id == target
    assert rows("dispatch", "Incident").count() == 3
    members = rows("dispatch", "IncidentMembership")
    assert set(
        members.filter(incident_id=target).values_list(
            "original_building_id", flat=True
        )
    ) == set(houses)
    assert members.get(incident_id=source).original_building_id == houses[2]
    assert members.get(incident_id=source).end_reason == "MERGED"
    assert rows("reports", "Report").count() == 4
    assert rows("reports", "ReportRepairLink").get().repair_id == repair
    assert rows("repairs", "RepairAffectedBuilding").get().building_id == houses[0]
    assert rows("catalog", "BuildingService").count() == 3
    assert rows("events", "AuditEvent").get().after == {"target_id": str(target)}
    assert dict(
        rows("dispatch", "IncidentBucket").values_list("building_id", "incident_id")
    ) == {
        houses[0]: target,
        houses[1]: target,
        houses[2]: successor,
    }
