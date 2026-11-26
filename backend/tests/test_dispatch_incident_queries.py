import pytest
from django.test import Client

from dispatch.incident_records import IncidentRecord
from dispatch.selectors import incident_results
from reports.models import Report
from reports.processing import process_report


@pytest.mark.django_db
def test_incident_list_serialization_does_not_query_memberships_per_incident(
    demo, send_report, django_assert_num_queries
):
    for building in demo:
        for index in range(3):
            send_report(building, f"{building.pk}-{index}")
    for report in Report.objects.order_by("received_at"):
        process_report(report.pk, report.processing_revision)

    incidents = list(incident_results({}))
    assert len(incidents) == 2

    with django_assert_num_queries(0):
        IncidentRecord(incidents, many=True).data
