import os

LOGIN_RATE_LIMIT = int(os.environ.get("LOGIN_RATE_LIMIT", 5))
LOGIN_RATE_WINDOW_SECONDS = int(os.environ.get("LOGIN_RATE_WINDOW_SECONDS", 900))


def cache_settings(redis_url):
    return {
        "auth_rate_limit": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": redis_url,
            "KEY_PREFIX": "heat-auth-rate-limit",
        }
    }


def django_settings(redis_url):
    return cache_settings(redis_url), LOGIN_RATE_LIMIT, LOGIN_RATE_WINDOW_SECONDS
