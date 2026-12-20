from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

from ...config import settings
from .base import (
    SourceRecord,
    SourceUnavailableError,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    sanitize_api_text,
    validate_search_args,
)

SEMANTIC_SCHOLAR_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
_FIELDS = (
    "title,abstract,year,authors,venue,externalIds,citationCount,url,"
    "publicationTypes"
)
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000


class RequestThrottle:
    def __init__(
        self,
        interval_seconds: float = 1.1,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if interval_seconds < 0:
            raise ValueError("interval_seconds must not be negative")
        self._interval_seconds = interval_seconds
        self._clock = clock
        self._sleep = sleep
        self._next_request_at = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = self._clock()
            delay = self._next_request_at - now
            if delay > 0:
                self._sleep(delay)
                now = self._clock()
            self._next_request_at = now + self._interval_seconds


_REQUEST_THROTTLE = RequestThrottle()


def _api_headers() -> dict[str, str] | None:
    key = settings.semantic_scholar_api_key.strip()
    if not key:
        return None
    if not key.isascii() or any(
        ord(character) < 33 or ord(character) > 126 for character in key
    ):
        raise ValueError("Invalid Semantic Scholar API key configuration")
    return {"x-api-key": key}


def _work_type(value: Any) -> str:
    if not isinstance(value, list):
        return "unknown"
    mappings = {
        "journalarticle": "journal-article",
        "conference": "proceedings",
        "review": "journal-article",
        "book": "book",
        "booksection": "book-chapter",
    }
    for item in value:
        if isinstance(item, str):
            mapped = mappings.get(item.casefold().replace("-", "").replace("_", ""))
            if mapped:
                return mapped
    return "unknown"


def _parse_item(item: Any) -> SourceRecord | None:
    if not isinstance(item, dict):
        return None
    title = optional_api_text(item.get("title"), _TITLE_LIMIT)
    if title is None:
        return None

    external_id = optional_api_text(item.get("paperId"), 500)
    external_ids = item.get("externalIds")
    if not isinstance(external_ids, dict):
        external_ids = {}
    doi = normalize_api_doi(external_ids.get("DOI"))
    if external_id is None:
        external_id = doi
    if external_id is None:
        return None

    author_values = item.get("authors")
    authors: list[str] = []
    if isinstance(author_values, list):
        for author in author_values:
            if not isinstance(author, dict):
                continue
            name = optional_api_text(author.get("name"), 200)
            if name:
                authors.append(name)

    year = item.get("year")
    if type(year) is not int:
        year = None
    cited_by_count = item.get("citationCount")
    if type(cited_by_count) is not int or cited_by_count < 0:
        cited_by_count = None
    abstract_value = item.get("abstract")
    abstract = (
        sanitize_api_text(abstract_value, _ABSTRACT_LIMIT)
        if isinstance(abstract_value, str)
        else None
    )
    abstract = abstract or None

    return SourceRecord(
        source_api="semantic_scholar",
        external_id=external_id,
        title=title,
        authors=authors,
        venue=optional_api_text(item.get("venue"), 500),
        year=year,
        doi=doi,
        url=safe_https_url(item.get("url")),
        abstract=abstract,
        cited_by_count=cited_by_count,
        is_retracted=False,
        work_type=_work_type(item.get("publicationTypes")),
    )


def _results(payload: Any) -> list[Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise SourceUnavailableError("semantic_scholar", "invalid response shape")
    return payload["data"]


def search(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    params: dict[str, str | int] = {
        "query": clean_query,
        "limit": clean_limit,
        "fields": _FIELDS,
    }
    payload = request_json(
        "semantic_scholar",
        SEMANTIC_SCHOLAR_SEARCH_URL,
        params=params,
        headers=_api_headers(),
        before_request=_REQUEST_THROTTLE.wait,
    )
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]
