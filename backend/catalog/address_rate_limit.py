import logging

from django.conf import settings
from django.core.cache import caches
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

from config.client_ip import client_ip
from config.errors import ApiFailure

logger = logging.getLogger("heat.addresses")


def _key(action, scope, value):
    identity = f"{action}\0{scope}\0{value}"
    digest = salted_hmac(
        "heat.catalog.address", identity, algorithm="sha256"
    ).hexdigest()
    return f"address:{digest}"


def _increment(cache, key, window):
    if cache.add(key, 1, timeout=window):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        if cache.add(key, 1, timeout=window):
            return 1
        return cache.incr(key)


def enforce_address_rate_limit(request, action):
    if action == "search":
        prefix = "DADATA_SEARCH"
    elif action == "resolve":
        prefix = "DADATA_RESOLVE"
    else:
        raise ValueError("Unsupported address rate limit action")

    ip_limit = getattr(settings, f"{prefix}_IP_LIMIT")
    session_limit = getattr(settings, f"{prefix}_SESSION_LIMIT")
    window = getattr(settings, f"{prefix}_RATE_WINDOW_SECONDS")
    counters = [(_key(action, "ip", client_ip(request)), ip_limit)]
    csrf_cookie = request.COOKIES.get(settings.CSRF_COOKIE_NAME, "")
    if csrf_cookie:
        counters.append((_key(action, "session", csrf_cookie), session_limit))

    try:
        cache = caches["auth_rate_limit"]
        exceeded = any(
            _increment(cache, key, window) > limit for key, limit in counters
        )
    except RedisError:
        logger.warning("address_rate_limit_unavailable", exc_info=True)
        raise ApiFailure(
            "ADDRESS_RATE_LIMIT_UNAVAILABLE",
            503,
            "Защита поиска адресов временно недоступна.",
        ) from None

    if exceeded:
        raise ApiFailure(
            "RATE_LIMITED",
            429,
            "Превышен лимит запросов к поиску адресов. Повторите позже.",
            retry_after_seconds=window,
        )
