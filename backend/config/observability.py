import logging
import re

_PUBLIC_URL = re.compile(r"(/(?:api/v1/public/reports|report)/)[^\s/?]+")


class MaskPublicLinks(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        masked = _PUBLIC_URL.sub(r"\1[redacted]", message)
        if masked != message:
            record.msg = masked
            record.args = ()
        return True


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"mask_public_links": {"()": MaskPublicLinks}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "filters": ["mask_public_links"]},
    },
    "loggers": {
        "heat": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.server": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
