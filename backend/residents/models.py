from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class ResidentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="resident_profile",
    )
    reporter_session = models.OneToOneField(
        "reports.ReporterSession", on_delete=models.PROTECT
    )
    account_number = models.CharField(max_length=20, unique=True, editable=False)
    full_name = models.CharField(max_length=180)
    email = models.EmailField()
    building = models.ForeignKey("catalog.Building", on_delete=models.PROTECT)
    services = models.JSONField(default=list)
    consent_version = models.CharField(max_length=40, blank=True)
    consented_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="unique_resident_email")
        ]
