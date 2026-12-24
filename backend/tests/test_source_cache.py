from concurrent.futures import ThreadPoolExecutor

import pytest

from app.services.sources import cache
from app.services.sources.base import SourceRecord, SourceUnavailableError


def synthetic_record(title="Synthetic source"):
    return SourceRecord(
        source_api="crossref",
        external_id="10.0000/synthetic-cache",
        title=title,
        authors=[],
    )


@pytest.fixture(autouse=True)
def clear_search_cache(monkeypatch):
    cache._SEARCH_CACHE.clear()
    cache._DOI_ENRICHMENT_CACHE.clear()
    monkeypatch.setattr(cache.settings, "source_cache_enabled", True)
    yield
    cache._SEARCH_CACHE.clear()
    cache._DOI_ENRICHMENT_CACHE.clear()


def test_ttl_cache_hit_and_miss():
    now = [100.0]
    values = cache.TTLCache(ttl_seconds=10, max_entries=2, clock=lambda: now[0])

    assert values.get("a") == (False, None)
    values.set("a", ["first"])
    assert values.get("a") == (True, ["first"])


def test_ttl_cache_expires_using_injected_clock():
    now = [100.0]
    values = cache.TTLCache(ttl_seconds=5, clock=lambda: now[0])
    values.set("a", ["first"])

    now[0] = 104.9
    assert values.get("a") == (True, ["first"])
    now[0] = 105.0
    assert values.get("a") == (False, None)


def test_default_ttl_and_entry_limit():
    now = [0.0]
    values = cache.TTLCache(clock=lambda: now[0])
    for key in range(257):
        values.set(key, key)

    assert len(values) == 256
    assert values.get(0) == (False, None)
    assert values.get(1) == (True, 1)
    now[0] = 3599.0
    assert values.get(1) == (True, 1)
    now[0] = 3600.0
    assert values.get(1) == (False, None)


def test_ttl_cache_evicts_least_recently_used_entry():
    values = cache.TTLCache(ttl_seconds=60, max_entries=2)
    values.set("a", ["a"])
    values.set("b", ["b"])
    assert values.get("a") == (True, ["a"])
    values.set("c", ["c"])

    assert values.get("a") == (True, ["a"])
    assert values.get("b") == (False, None)
    assert values.get("c") == (True, ["c"])


def test_cached_search_caches_successful_results_and_empty_results():
    calls = []

    def search(query, limit):
        calls.append((query, limit))
        return []

    assert cache.cached_search(search, "crossref", "  Sample   Query ", 5) == []
    assert cache.cached_search(search, "crossref", "sample query", 5) == []

    assert calls == [("  Sample   Query ", 5)]


def test_cached_search_uses_source_and_limit_as_key_fields():
    calls = []

    def search(query, limit):
        calls.append((query, limit))
        return [synthetic_record(f"{query}:{limit}")]

    first = cache.cached_search(search, "crossref", "same query", 5)
    cache.cached_search(search, "crossref", "same query", 10)
    cache.cached_search(search, "openalex", "same query", 5)

    assert first[0].title == "same query:5"
    assert len(calls) == 3


def test_failed_search_is_not_cached():
    calls = []

    def search(_query, _limit):
        calls.append(None)
        raise SourceUnavailableError("crossref", "synthetic failure")

    for _ in range(2):
        with pytest.raises(SourceUnavailableError):
            cache.cached_search(search, "crossref", "retry me", 5)

    assert len(calls) == 2


def test_cached_openalex_doi_lookup_uses_a_sorted_batch_key():
    calls = []

    def lookup(dois):
        calls.append(dois)
        return [synthetic_record("enriched")]

    first = cache.cached_openalex_doi_lookup(
        lookup, ["10.1234/second", "10.1234/first"]
    )
    second = cache.cached_openalex_doi_lookup(
        lookup, ["10.1234/first", "10.1234/second"]
    )

    assert first[0].title == second[0].title == "enriched"
    assert calls == [["10.1234/second", "10.1234/first"]]


def test_failed_openalex_doi_lookup_is_not_cached():
    calls = []

    def lookup(_dois):
        calls.append(True)
        raise SourceUnavailableError("openalex", "synthetic failure")

    for _ in range(2):
        with pytest.raises(SourceUnavailableError):
            cache.cached_openalex_doi_lookup(lookup, ["10.1234/synthetic"])

    assert len(calls) == 2


def test_disabled_setting_bypasses_cache(monkeypatch):
    calls = []

    def search(query, limit):
        calls.append((query, limit))
        return []

    monkeypatch.setattr(cache.settings, "source_cache_enabled", False)
    cache.cached_search(search, "crossref", "same query", 5)
    cache.cached_search(search, "crossref", "same query", 5)

    assert len(calls) == 2


def test_cache_is_safe_under_concurrent_access():
    values = cache.TTLCache(ttl_seconds=60, max_entries=32)

    def worker(worker_id):
        for index in range(100):
            key = (worker_id + index) % 40
            values.set(key, [worker_id, index])
            values.get(key)

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(8)))

    assert len(values) <= 32
