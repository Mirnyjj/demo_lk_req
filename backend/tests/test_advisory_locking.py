from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from django.db import close_old_connections, connections, transaction

from dispatch.locking import lock_buckets

pytestmark = pytest.mark.django_db(transaction=True)


def _run_in_transaction(function):
    close_old_connections()
    try:
        with transaction.atomic():
            return function()
    finally:
        connections.close_all()


def test_different_buckets_enter_critical_section_concurrently():
    barrier = Barrier(2)

    def worker(pair):
        def critical_section():
            lock_buckets([pair])
            barrier.wait(timeout=5)
            return True

        return _run_in_transaction(critical_section)

    pairs = [(101, "HEATING"), (202, "HEATING")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, pairs))

    assert results == [True, True]


def test_same_bucket_is_serialized_until_transaction_finishes():
    first_entered = Event()
    release_first = Event()
    second_started = Event()
    second_entered = Event()

    def first():
        def critical_section():
            lock_buckets([(303, "HOT_WATER")])
            first_entered.set()
            assert release_first.wait(timeout=5)

        return _run_in_transaction(critical_section)

    def second():
        def critical_section():
            assert first_entered.wait(timeout=5)
            second_started.set()
            lock_buckets([(303, "HOT_WATER")])
            second_entered.set()

        return _run_in_transaction(critical_section)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_future = pool.submit(first)
        assert first_entered.wait(timeout=5)
        second_future = pool.submit(second)
        try:
            assert second_started.wait(timeout=5)
            assert not second_entered.wait(timeout=0.25)
        finally:
            release_first.set()
        first_future.result(timeout=5)
        second_future.result(timeout=5)

    assert second_entered.is_set()


def test_multi_bucket_lock_order_is_independent_of_input_order():
    start = Barrier(2)
    pairs = [(404, "HEATING"), (505, "HOT_WATER")]

    def worker(requested_pairs):
        def critical_section():
            start.wait(timeout=5)
            lock_buckets(requested_pairs)
            return True

        return _run_in_transaction(critical_section)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(worker, pairs)
        second = pool.submit(worker, list(reversed(pairs)))
        assert first.result(timeout=7) is True
        assert second.result(timeout=7) is True
