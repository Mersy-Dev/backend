import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.services.retrieval_limits import (
    SearchSubmissionQuota,
    SlidingWindowRequestLimiter,
    retrieval_session_slot,
)


def test_global_request_limiter_waits_for_sliding_window():
    now = [0.0]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    limiter = SlidingWindowRequestLimiter(
        limit=2,
        window_seconds=60,
        clock=lambda: now[0],
        sleep=sleep,
    )
    limiter.wait()
    limiter.wait()
    limiter.wait()

    assert waits == [60]
    assert len(limiter._timestamps) == 1


def test_request_limiter_does_not_sleep_past_deadline():
    now = [0.0]
    sleeps = []

    limiter = SlidingWindowRequestLimiter(
        limit=1,
        window_seconds=60,
        clock=lambda: now[0],
        sleep=lambda seconds: sleeps.append(seconds),
    )
    limiter.wait()

    with pytest.raises(TimeoutError, match="limiter deadline"):
        limiter.wait(deadline_monotonic=30.0)

    assert sleeps == []


def test_user_submission_quota_expires_and_can_release_reservations():
    now = [0.0]
    quota = SearchSubmissionQuota(
        limit=2,
        window_seconds=100,
        clock=lambda: now[0],
    )
    first = quota.reserve("user-id")
    second = quota.reserve("user-id")
    assert first is not None
    assert second is not None
    assert quota.reserve("user-id") is None
    quota.release("user-id", first)
    assert quota.reserve("user-id") is not None

    now[0] = 101
    assert quota.reserve("user-id") is not None


def test_retrieval_session_slots_limit_concurrent_sessions_to_two():
    lock = threading.Lock()
    active = 0
    maximum_active = 0

    def run_session():
        nonlocal active, maximum_active
        with retrieval_session_slot():
            with lock:
                active += 1
                maximum_active = max(maximum_active, active)
            time.sleep(0.02)
            with lock:
                active -= 1

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda _index: run_session(), range(6)))

    assert maximum_active == 2


def test_unmarked_tests_cannot_open_external_sockets():
    with socket.socket() as sock:
        with pytest.raises(RuntimeError, match="network access is blocked"):
            sock.connect(("203.0.113.10", 443))
