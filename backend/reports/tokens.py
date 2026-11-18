import hashlib
import json
from datetime import timedelta
from uuid import UUID

from django.core import signing
from django.utils.crypto import salted_hmac

from .classifier import VERSION

REPORTER_COOKIE = "reporter_session"
REPORTER_LIFETIME = timedelta(days=30)
IDEMPOTENCY_LIFETIME = timedelta(hours=24)
CONFIRMATION_LIFETIME = timedelta(minutes=10)


def digest(values):
    return hashlib.sha256(
        json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def reporter_token(session_id):
    return signing.Signer(salt="heat.reporter").sign(str(session_id))


def reporter_id(request):
    try:
        return UUID(
            signing.Signer(salt="heat.reporter").unsign(
                request.COOKIES.get(REPORTER_COOKIE, "")
            )
        )
    except (signing.BadSignature, ValueError):
        return None


def status_token(report):
    payload = f"{report.pk.hex}.{int(report.expires_at.timestamp())}"
    return signing.Signer(salt="heat.public-report", sep=".").sign(payload)


def status_report_id(token):
    try:
        payload = signing.Signer(salt="heat.public-report", sep=".").unsign(token)
        report_id, _ = payload.split(".")
        return UUID(report_id)
    except (signing.BadSignature, ValueError):
        return None


def confirmation_token(building, description, service, session_id, now):
    payload = {
        "fingerprint": digest([building.normalized_address, description, service]),
        "session": salted_hmac(
            "heat.confirmation.session", str(session_id), algorithm="sha256"
        ).hexdigest(),
        "version": VERSION,
        "expires": (now + CONFIRMATION_LIFETIME).timestamp(),
    }
    return signing.Signer(salt="heat.service-confirmation").sign_object(payload)


def confirmed(token, building, description, service, session_id, now):
    signer = signing.Signer(salt="heat.service-confirmation")
    try:
        actual = signer.unsign_object(token or "")
        expected = signer.unsign_object(
            confirmation_token(building, description, service, session_id, now)
        )
        expires = actual.pop("expires")
        expected.pop("expires")
        return actual == expected and now.timestamp() < expires
    except (signing.BadSignature, ValueError, KeyError, TypeError, AttributeError):
        return False
