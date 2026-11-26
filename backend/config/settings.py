import os
from ipaddress import ip_network
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from . import auth_settings
from .observability import LOGGING as LOGGING

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "").lower() in {"1", "true"}
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "ru"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "channels",
    "catalog",
    "repairs",
    "reports",
    "residents",
    "dispatch",
    "events",
]
MIDDLEWARE = [
    "config.errors.request_tracking",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    },
]
DATABASES = {
    "default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=0)
}
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Heat Dispatcher requires PostgreSQL.")
if test_database := os.environ.get("DJANGO_TEST_DATABASE_NAME"):
    DATABASES["default"]["TEST"] = {"NAME": test_database}
REDIS_URL = auth_settings.REDIS_URL
CACHES, LOGIN_RATE_LIMIT, LOGIN_RATE_WINDOW_SECONDS = auth_settings.django_settings()
AUTH_PASSWORD_VALIDATORS = auth_settings.AUTH_PASSWORD_VALIDATORS
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            # Channels waits up to five seconds for a message on an idle channel.
            "hosts": [
                {
                    "address": REDIS_URL,
                    "socket_connect_timeout": 1,
                    "socket_timeout": 10,
                }
            ],
            "group_expiry": 3600,
        },
    },
}
CELERY_BROKER_URL = REDIS_URL
CELERY_BROKER_CONNECTION_TIMEOUT = 1
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 1, "socket_timeout": 1}
CELERY_BEAT_SCHEDULE = {
    "deliver-outbox": {"task": "events.deliver_outbox", "schedule": 1},
    "reconcile-queue": {"task": "events.reconcile", "schedule": 15},
    "evaluate-windows": {"task": "dispatch.evaluate_windows", "schedule": 15},
    "purge-report-text": {"task": "reports.purge_report_text", "schedule": 3600},
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication"
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["config.parsers.LimitedJSONParser"],
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Heat Dispatcher",
    "VERSION": "1.1.0",
    "ENUM_NAME_OVERRIDES": {
        "ServiceEnum": "catalog.choices.Service",
        "PriorityEnum": "dispatch.models.Priority",
        "IncidentStateEnum": "dispatch.models.IncidentState",
        "ReportStateEnum": "reports.models.Report.State",
        "RepairTypeEnum": "repairs.models.RepairWork.Type",
        "RepairStatusEnum": "repairs.models.RepairWork.Status",
    },
}

COOKIE_SECURE = os.environ.get("DJANGO_COOKIE_SECURE", "0" if DEBUG else "1") == "1"
SESSION_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SECURE = COOKIE_SECURE
CSRF_FAILURE_VIEW = "config.errors.csrf_failure"
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", os.environ.get("CSRF_TRUSTED_ORIGINS", "")
    ).split(",")
    if origin.strip()
]
DATA_UPLOAD_MAX_MEMORY_SIZE = 32 * 1024
SECURE_REFERRER_POLICY = "no-referrer"

REPORT_SESSION_LIMIT = int(os.environ.get("REPORT_SESSION_LIMIT", 10))
REPORT_IP_LIMIT = int(os.environ.get("REPORT_IP_LIMIT", 60))
REPORT_RETENTION_DAYS = int(os.environ.get("REPORT_RETENTION_DAYS", 30))
DADATA_SEARCH_IP_LIMIT = int(os.environ.get("DADATA_SEARCH_IP_LIMIT", 30))
DADATA_SEARCH_SESSION_LIMIT = int(os.environ.get("DADATA_SEARCH_SESSION_LIMIT", 20))
DADATA_SEARCH_RATE_WINDOW_SECONDS = int(
    os.environ.get("DADATA_SEARCH_RATE_WINDOW_SECONDS", 60)
)
DADATA_RESOLVE_IP_LIMIT = int(os.environ.get("DADATA_RESOLVE_IP_LIMIT", 10))
DADATA_RESOLVE_SESSION_LIMIT = int(os.environ.get("DADATA_RESOLVE_SESSION_LIMIT", 5))
DADATA_RESOLVE_RATE_WINDOW_SECONDS = int(
    os.environ.get("DADATA_RESOLVE_RATE_WINDOW_SECONDS", 600)
)
REPORT_TRUSTED_PROXIES = tuple(
    ip_network(value.strip())
    for value in os.environ.get("REPORT_TRUSTED_PROXIES", "").split(",")
    if value.strip()
)
CLUSTER_WINDOW_MINUTES = int(os.environ.get("CLUSTER_WINDOW_MINUTES", 60))
CLUSTER_MIN_VOTES = int(os.environ.get("CLUSTER_MIN_VOTES", 3))
MAP_OBJECT_LIMIT = int(os.environ.get("MAP_OBJECT_LIMIT", 2000))
OUTBOX_FAST_DELIVERY = True
