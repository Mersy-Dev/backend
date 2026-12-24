from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock
from typing import Callable, Iterator


class SlidingWindowRequestLimiter:
    def __init__(
        self,
        limit: int = 60,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock
        self._sleep = sleep
        self._timestamps: deque[float] = deque()
        self._lock = Lock()
        self.wait_seconds = 0.0
        self.requests_started = 0
        self.requests_finished = 0

    def wait(self, deadline_monotonic: float | None = None) -> None:
        while True:
            with self._lock:
                now = self._clock()
                cutoff = now - self._window_seconds
                while self._timestamps and self._timestamps[0] <= cutoff:
                    self._timestamps.popleft()
                if len(self._timestamps) < self._limit:
                    self._timestamps.append(now)
                    self.requests_started += 1
                    return
                delay = self._window_seconds - (now - self._timestamps[0])
            if deadline_monotonic is not None:
                remaining = deadline_monotonic - self._clock()
                if remaining <= 0 or delay > remaining:
                    raise TimeoutError("source limiter deadline exceeded")
            self.wait_seconds += max(delay, 0.0)
            self._sleep(max(delay, 0.0))

    def reset(self) -> None:
        with self._lock:
            self._timestamps.clear()
            self.wait_seconds = 0.0
            self.requests_started = 0
            self.requests_finished = 0


class SearchSubmissionQuota:
    def __init__(
        self,
        limit: int = 10,
        window_seconds: float = 24 * 60 * 60,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock
        self._submissions: dict[str, deque[tuple[float, object]]] = defaultdict(deque)
        self._lock = Lock()

    def reserve(self, user_id: str) -> object | None:
        now = self._clock()
        cutoff = now - self._window_seconds
        with self._lock:
            for existing_user_id in list(self._submissions):
                events = self._submissions[existing_user_id]
                while events and events[0][0] <= cutoff:
                    events.popleft()
                if not events:
                    del self._submissions[existing_user_id]

            events = self._submissions[user_id]
            if len(events) >= self._limit:
                return None
            token = object()
            events.append((now, token))
            return token

    def release(self, user_id: str, token: object) -> None:
        with self._lock:
            events = self._submissions.get(user_id)
            if events is None:
                return
            self._submissions[user_id] = deque(
                (timestamp, existing_token)
                for timestamp, existing_token in events
                if existing_token is not token
            )
            if not self._submissions[user_id]:
                del self._submissions[user_id]

    def clear(self) -> None:
        with self._lock:
            self._submissions.clear()


source_request_limiter = SlidingWindowRequestLimiter()
search_submission_quota = SearchSubmissionQuota()
reference_submission_quota = SearchSubmissionQuota()
retrieval_session_semaphore = BoundedSemaphore(2)


@contextmanager
def retrieval_session_slot() -> Iterator[None]:
    with retrieval_session_semaphore:
        yield
