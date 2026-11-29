from ipaddress import ip_address

from django.conf import settings


def client_ip(request):
    meta = request.META
    try:
        remote = ip_address(meta.get("REMOTE_ADDR", ""))
    except ValueError:
        return "unknown"

    if any(remote in network for network in settings.REPORT_TRUSTED_PROXIES):
        try:
            return str(ip_address(meta.get("HTTP_X_REAL_IP", "")))
        except ValueError:
            pass
    return str(remote)
