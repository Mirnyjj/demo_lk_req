from django.urls import path

from repairs.api import RepairDetailView, RepairListView, ReprocessRepairView

from .building_api import BuildingsView
from .map_api import CatalogView, MapView
from .views import (
    ClaimView,
    ClassifyView,
    IncidentDetailView,
    IncidentListView,
    LinkView,
    MergeView,
    PriorityView,
    ReportDetailView,
    ReportListView,
    ReprocessReportView,
    ResolveView,
)

urlpatterns = [
    path("map", MapView.as_view(), name="dispatch-map"),
    path("catalog", CatalogView.as_view(), name="dispatch-catalog"),
    path("buildings", BuildingsView.as_view(), name="dispatch-buildings"),
    path("reports", ReportListView.as_view(), name="dispatch-reports"),
    path(
        "reports/<uuid:report_id>", ReportDetailView.as_view(), name="dispatch-report"
    ),
    path(
        "reports/<uuid:report_id>/classify",
        ClassifyView.as_view(),
        name="dispatch-classify-report",
    ),
    path(
        "reports/<uuid:report_id>/reprocess",
        ReprocessReportView.as_view(),
        name="dispatch-reprocess-report",
    ),
    path("incidents", IncidentListView.as_view(), name="dispatch-incidents"),
    path(
        "incidents/<uuid:incident_id>",
        IncidentDetailView.as_view(),
        name="dispatch-incident",
    ),
    path(
        "incidents/<uuid:incident_id>/claim", ClaimView.as_view(), name="dispatch-claim"
    ),
    path(
        "incidents/<uuid:incident_id>/resolve",
        ResolveView.as_view(),
        name="dispatch-resolve",
    ),
    path(
        "incidents/<uuid:incident_id>/priority",
        PriorityView.as_view(),
        name="dispatch-priority",
    ),
    path(
        "incidents/<uuid:incident_id>/link-repair",
        LinkView.as_view(),
        name="dispatch-link",
    ),
    path(
        "incidents/<uuid:incident_id>/merge", MergeView.as_view(), name="dispatch-merge"
    ),
    path("repairs", RepairListView.as_view(), name="dispatch-repairs"),
    path(
        "repairs/<uuid:repair_id>", RepairDetailView.as_view(), name="dispatch-repair"
    ),
    path(
        "repairs/<uuid:repair_id>/reprocess",
        ReprocessRepairView.as_view(),
        name="dispatch-reprocess-repair",
    ),
]
