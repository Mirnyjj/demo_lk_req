from django.urls import path

from .views import (
    LoginView,
    LogoutView,
    ProfileView,
    RegisterView,
    ResidentReportsView,
    SessionView,
)

urlpatterns = [
    path("register", RegisterView.as_view(), name="resident-register"),
    path("login", LoginView.as_view(), name="resident-login"),
    path("logout", LogoutView.as_view(), name="resident-logout"),
    path("session", SessionView.as_view(), name="resident-session"),
    path("profile", ProfileView.as_view(), name="resident-profile"),
    path("reports", ResidentReportsView.as_view(), name="resident-reports"),
]
