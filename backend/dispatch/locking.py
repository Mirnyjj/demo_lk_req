from django.db import connection


def lock_dispatch():
    # Dispatch mutations and repairs can affect several addresses at once.
    # Use one transaction lock even when the address catalog is empty.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [0x48454154, 1])
