import logging
from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.cache import caches
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError

from .errors import ApiFailure

logger = logging.getLogger("heat.auth")


def _cache_key(request, username):
    try:
        source = str(ip_address(request.META.get("REMOTE_ADDR", "")))
    except ValueError:
        source = "unknown"
    normalized = AbstractUser.normalize_username(username).casefold()
    identity = f"{source}\0{normalized}"
    digest = salted_hmac("heat.auth.login", identity, algorithm="sha256").hexdigest()
    return f"login:{digest}"


def _increment(cache, key):
    if cache.add(key, 1, timeout=settings.LOGIN_RATE_WINDOW_SECONDS):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        if cache.add(key, 1, timeout=settings.LOGIN_RATE_WINDOW_SECONDS):
            return 1
        return cache.incr(key)


def reserve_login_attempt(request, username):
    key = _cache_key(request, username)
    try:
        attempts = _increment(caches["auth_rate_limit"], key)
    except RedisError:
        logger.warning("login_rate_limit_unavailable", exc_info=True)
        return None
    if attempts > settings.LOGIN_RATE_LIMIT:
        raise ApiFailure(
            "RATE_LIMITED",
            429,
            "Слишком много попыток входа. Повторите позже.",
            retry_after_seconds=settings.LOGIN_RATE_WINDOW_SECONDS,
        )
    return key


def clear_login_attempts(key):
    if key is None:
        return
    try:
        caches["auth_rate_limit"].delete(key)
    except RedisError:
        logger.warning("login_rate_limit_reset_unavailable", exc_info=True)
