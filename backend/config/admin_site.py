from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers

from .errors import ApiFailure
from .login_rate_limit import clear_login_attempts, reserve_login_attempt


class RateLimitedAdminAuthenticationForm(AdminAuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        if not username or not self.cleaned_data.get("password"):
            return super().clean()
        attempt = reserve_login_attempt(self.request, username)
        cleaned = super().clean()
        clear_login_attempts(attempt)
        return cleaned


class HeatAdminSite(AdminSite):
    login_form = RateLimitedAdminAuthenticationForm

    @login_not_required
    def login(self, request, extra_context=None):
        try:
            return super().login(request, extra_context)
        except ApiFailure as failure:
            response = HttpResponse(
                failure.message, status=failure.status, content_type="text/plain"
            )
            if retry_after := failure.extra.get("retry_after_seconds"):
                response["Retry-After"] = str(retry_after)
            add_never_cache_headers(response)
            return response
