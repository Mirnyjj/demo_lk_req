from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from catalog.address_api import AddressResolveView, MapConfigView
from reports.report_api import ReportStatusView, SubmitReportView
from reports.views import AddressView, BuildingStatusView, SessionView

from .health import LiveView, ReadyView
from .session import LoginView, LogoutView, MeView

handler404 = "config.errors.not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/schema", SpectacularAPIView.as_view(), name="openapi"),
    path("api/v1/public/session", SessionView.as_view(), name="reporter-session"),
    path("api/v1/public/addresses", AddressView.as_view(), name="public-addresses"),
    path(
        "api/v1/public/addresses/resolve",
        AddressResolveView.as_view(),
        name="resolve-address",
    ),
    path("api/v1/public/map-config", MapConfigView.as_view(), name="map-config"),
    path(
        "api/v1/public/buildings/<int:building_id>/status",
        BuildingStatusView.as_view(),
        name="building-status",
    ),
    path("api/v1/public/reports", SubmitReportView.as_view(), name="submit-report"),
    path(
        "api/v1/public/reports/<str:token>/status",
        ReportStatusView.as_view(),
        name="report-status",
    ),
    path("api/v1/session/login", LoginView.as_view(), name="staff-login"),
    path("api/v1/session/logout", LogoutView.as_view(), name="staff-logout"),
    path("api/v1/session/me", MeView.as_view(), name="staff-session"),
    path("api/v1/health/live", LiveView.as_view(), name="live"),
    path("api/v1/health/ready", ReadyView.as_view(), name="ready"),
    path("api/v1/dispatch/", include("dispatch.urls")),
    path("api/v1/resident/", include("residents.urls")),
]
