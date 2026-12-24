from __future__ import annotations

import copy
import time
from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from typing import Callable, Generic, Hashable, TypeVar

from ...config import settings
from .base import SourceRecord

T = TypeVar("T")
SearchFunction = Callable[[str, int], list[SourceRecord]]
CacheKey = tuple[str, str, int]


@dataclass(frozen=True)
class _CachedSearchResult:
    records: list[SourceRecord]
    cost_usd: float | None = None


@dataclass(frozen=True)
class _CacheEntry(Generic[T]):
    expires_at: float
    value: T


class TTLCache(Generic[T]):
    """A process-local, lock-protected TTL cache with least-recently-used eviction."""

    def __init__(
        self,
        ttl_seconds: float = 3600,
        max_entries: int = 256,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError("max_entries must be a positive integer")
        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._clock = clock
        self._entries: OrderedDict[Hashable, _CacheEntry[T]] = OrderedDict()
        self._lock = RLock()

    def _remove_expired(self, now: float) -> None:
        expired = [
            key for key, entry in self._entries.items() if entry.expires_at <= now
        ]
        for key in expired:
            self._entries.pop(key, None)

    def get(self, key: Hashable) -> tuple[bool, T | None]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            if entry.expires_at <= self._clock():
                self._entries.pop(key, None)
                return False, None
            self._entries.move_to_end(key)
            return True, copy.deepcopy(entry.value)

    def set(self, key: Hashable, value: T) -> None:
        with self._lock:
            now = self._clock()
            self._remove_expired(now)
            self._entries[key] = _CacheEntry(
                expires_at=now + self._ttl_seconds,
                value=copy.deepcopy(value),
            )
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def __len__(self) -> int:
        with self._lock:
            self._remove_expired(self._clock())
            return len(self._entries)


_SEARCH_CACHE: TTLCache[_CachedSearchResult] = TTLCache()
_DOI_ENRICHMENT_CACHE: TTLCache[
    list[SourceRecord] | _CachedSearchResult
] = TTLCache()


def cached_search(
    source_module_search_fn: SearchFunction,
    api_name: str,
    query: str,
    limit: int,
    *,
    on_cache_lookup: Callable[[bool], None] | None = None,
    cost_getter: Callable[[], float | None] | None = None,
    on_cost: Callable[[float], None] | None = None,
) -> list[SourceRecord]:
    """Cache successful source searches in process memory only."""
    if api_name not in {
        "crossref",
        "openalex",
        "openalex-semantic",
        "semantic_scholar",
        "semantic_scholar_snippets",
        "semantic_scholar_with_papers",
        "europe_pmc",
    }:
        raise ValueError("unsupported source API name")
    if not isinstance(query, str):
        raise TypeError("query must be text")
    if type(limit) is not int:
        raise TypeError("limit must be an integer")
    if not settings.source_cache_enabled:
        if on_cache_lookup is not None:
            on_cache_lookup(False)
        result = source_module_search_fn(query, limit)
        cost = cost_getter() if cost_getter is not None else None
        if cost is not None and on_cost is not None:
            on_cost(cost)
        return result

    normalized_query = " ".join(query.split()).casefold()
    key: CacheKey = (api_name, normalized_query, limit)
    found, result = _SEARCH_CACHE.get(key)
    if on_cache_lookup is not None:
        on_cache_lookup(found)
    if found:
        if result is None:
            raise RuntimeError("Cache entry is missing its successful result")
        if result.cost_usd is not None and on_cost is not None:
            on_cost(result.cost_usd)
        return result.records

    records = source_module_search_fn(query, limit)
    cost = cost_getter() if cost_getter is not None else None
    if isinstance(records, list):
        _SEARCH_CACHE.set(key, _CachedSearchResult(records, cost))
    if cost is not None and on_cost is not None:
        on_cost(cost)
    return records


def cached_openalex_doi_lookup(
    lookup_fn: Callable[[list[str]], list[SourceRecord]],
    dois: list[str],
    *,
    cost_getter: Callable[[], float | None] | None = None,
    on_cost: Callable[[float], None] | None = None,
) -> list[SourceRecord]:
    """Cache successful batched DOI lookups in process memory only."""
    normalized_dois = tuple(sorted({doi.casefold() for doi in dois}))
    if not settings.source_cache_enabled:
        result = lookup_fn(dois)
        cost = cost_getter() if cost_getter is not None else None
        if cost is not None and on_cost is not None:
            on_cost(cost)
        return result

    found, result = _DOI_ENRICHMENT_CACHE.get(normalized_dois)
    if found:
        if result is None:
            raise RuntimeError("Cache entry is missing its successful result")
        if isinstance(result, _CachedSearchResult):
            if result.cost_usd is not None and on_cost is not None:
                on_cost(result.cost_usd)
            return result.records
        return result

    records = lookup_fn(dois)
    cost = cost_getter() if cost_getter is not None else None
    if isinstance(records, list):
        _DOI_ENRICHMENT_CACHE.set(
            normalized_dois,
            _CachedSearchResult(records, cost),
        )
    if cost is not None and on_cost is not None:
        on_cost(cost)
    return records
