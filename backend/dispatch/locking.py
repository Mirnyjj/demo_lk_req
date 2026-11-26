import hashlib
import struct

from django.db import connection


_BUCKET_LOCK_NAMESPACE = b"heat-dispatcher:incident-bucket:v1:"


def _bucket_lock_key(building_id, service):
    """Return a stable signed bigint in a namespace reserved for bucket locks."""
    payload = (
        _BUCKET_LOCK_NAMESPACE
        + str(int(building_id)).encode("ascii")
        + b":"
        + str(service).encode("utf-8")
    )
    digest = hashlib.blake2b(payload, digest_size=8).digest()
    return struct.unpack(">q", digest)[0]


def lock_buckets(pairs):
    """Acquire transaction-scoped locks for (building_id, service) pairs.

    All callers acquire the complete set in the same sorted key order. Hash
    collisions can only cause extra serialization; they cannot bypass a lock.
    """
    keys = sorted(
        {_bucket_lock_key(building_id, service) for building_id, service in pairs}
    )
    if not keys:
        return
    with connection.cursor() as cursor:
        for key in keys:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def lock_dispatch():
    # Legacy global guard remains until every mutation path has been migrated
    # and the multi-bucket race suite proves the replacement safe.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [0x48454154, 1])
