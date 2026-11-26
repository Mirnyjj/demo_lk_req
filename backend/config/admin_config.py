from django.contrib.admin.apps import AdminConfig


class HeatAdminConfig(AdminConfig):
    default_site = "config.admin_site.HeatAdminSite"
