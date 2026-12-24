from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

from ...config import settings
from .base import (
    SourceRecord,
    SourceUnavailableError,
    get_request_deadline,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    sanitize_api_text,
    set_request_deadline,
    validate_search_args,
)

SEMANTIC_SCHOLAR_SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
SEMANTIC_SCHOLAR_SNIPPET_URL = (
    "https://api.semanticscholar.org/graph/v1/snippet/search"
)
SEMANTIC_SCHOLAR_PAPER_BATCH_URL = (
    "https://api.semanticscholar.org/graph/v1/paper/batch"
)
_FIELDS = (
    "title,abstract,year,authors,venue,externalIds,citationCount,url,"
    "publicationTypes"
)
_SNIPPET_FIELDS = "snippet.text"
_SNIPPET_METADATA_FIELDS = "corpusId,externalIds,year,venue,citationCount,url"
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000
_SNIPPET_LIMIT = 10_000
_CLAIM_DELAY_CAP_SECONDS = 3.0
_SEMANTIC_BUDGET_LOCAL = threading.local()
logger = logging.getLogger(__name__)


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
        self.wait_seconds = 0.0
        self.requests_waited = 0

    def wait(self, deadline_monotonic: float | None = None) -> None:
        with self._lock:
            now = self._clock()
            if (
                deadline_monotonic is not None
                and now >= deadline_monotonic
            ):
                raise TimeoutError("Semantic Scholar request deadline exceeded")
            delay = self._next_request_at - now
            if delay > 0:
                if (
                    deadline_monotonic is not None
                    and delay > deadline_monotonic - now
                ):
                    raise TimeoutError("Semantic Scholar request deadline exceeded")
                self._sleep(delay)
                self.wait_seconds += delay
                self.requests_waited += 1
                now = self._clock()
                if (
                    deadline_monotonic is not None
                    and now >= deadline_monotonic
                ):
                    raise TimeoutError(
                        "Semantic Scholar request deadline exceeded"
                    )
            self._next_request_at = now + self._interval_seconds


@contextmanager
def _claim_delay_budget():
    previous_deadline = get_request_deadline()
    existing_budget = getattr(_SEMANTIC_BUDGET_LOCAL, "deadline", None)
    if existing_budget is None:
        deadline = time.monotonic() + _CLAIM_DELAY_CAP_SECONDS
        if previous_deadline is not None:
            deadline = min(deadline, previous_deadline)
        _SEMANTIC_BUDGET_LOCAL.deadline = deadline
    else:
        deadline = min(existing_budget, previous_deadline or existing_budget)
    set_request_deadline(deadline)
    try:
        yield
    finally:
        set_request_deadline(previous_deadline)
        if existing_budget is None:
            del _SEMANTIC_BUDGET_LOCAL.deadline


def _wait_for_semantic_request() -> None:
    _REQUEST_THROTTLE.wait(get_request_deadline())


def _trips_session_circuit(error: SourceUnavailableError) -> bool:
    return (
        (error.status_code == 429 and error.retry_attempted)
        or error.reason in {"network request failed", "timeout"}
    )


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


def _parse_snippet(item: Any) -> SourceRecord | None:
    if not isinstance(item, dict):
        return None
    paper = item.get("paper")
    snippet = item.get("snippet")
    if not isinstance(paper, dict) or not isinstance(snippet, dict):
        return None
    corpus_id = paper.get("corpusId")
    paper_id = paper.get("paperId")
    external_ids = paper.get("externalIds")
    if not isinstance(external_ids, dict):
        external_ids = {}
    doi = normalize_api_doi(external_ids.get("DOI"))
    external_id = (
        f"CorpusId:{corpus_id}"
        if type(corpus_id) is int and corpus_id > 0
        else optional_api_text(paper_id, 500)
        or doi
        or "semantic-scholar-snippet"
    )
    title = optional_api_text(paper.get("title"), _TITLE_LIMIT)
    text = snippet.get("text")
    if title is None or not isinstance(text, str):
        return None
    abstract = sanitize_api_text(text, _SNIPPET_LIMIT)
    if not abstract:
        return None

    snippet_kind = optional_api_text(snippet.get("kind"), 200)
    snippet_section = optional_api_text(snippet.get("section"), 500)

    authors: list[str] = []
    author_values = paper.get("authors")
    if isinstance(author_values, list):
        for author in author_values:
            if not isinstance(author, dict):
                continue
            name = optional_api_text(author.get("name"), 200)
            if name:
                authors.append(name)
    return SourceRecord(
        source_api="semantic_scholar",
        external_id=external_id,
        title=title,
        authors=authors,
        abstract=abstract,
        doi=doi,
        is_retracted=None,
        work_type="unknown",
        is_snippet=True,
        snippet_doi_resolved=doi is not None,
        snippet_kind=snippet_kind,
        snippet_section=snippet_section,
    )


def search_snippets(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    with _claim_delay_budget():
        payload = request_json(
            "semantic_scholar",
            SEMANTIC_SCHOLAR_SNIPPET_URL,
            params={
                "query": clean_query,
                "limit": clean_limit,
                "fields": _SNIPPET_FIELDS,
            },
            headers=_api_headers(),
            before_request=_wait_for_semantic_request,
            max_attempts=2,
            timeout_seconds=1.5,
            deadline_safety_seconds=0.5,
            max_read_idle_seconds=0.25,
            retry_delay_cap_seconds=2.0,
            retry_status_codes={429},
        )
    records = [_parse_snippet(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]


def _lookup_snippet_metadata(
    corpus_ids: list[int],
) -> dict[int, dict[str, Any]]:
    if not corpus_ids:
        return {}
    with _claim_delay_budget():
        payload = request_json(
            "semantic_scholar",
            SEMANTIC_SCHOLAR_PAPER_BATCH_URL,
            params={"fields": _SNIPPET_METADATA_FIELDS},
            headers=_api_headers(),
            before_request=_wait_for_semantic_request,
            method="POST",
            json_body={
                "ids": [f"CorpusId:{corpus_id}" for corpus_id in corpus_ids]
            },
            max_attempts=2,
            timeout_seconds=1.5,
            deadline_safety_seconds=0.5,
            max_read_idle_seconds=0.25,
            retry_delay_cap_seconds=2.0,
            retry_status_codes={429},
        )
    if not isinstance(payload, list):
        raise SourceUnavailableError("semantic_scholar", "invalid response shape")

    metadata: dict[int, dict[str, Any]] = {}
    for item in payload:
        if not isinstance(item, dict):
            continue
        corpus_id = item.get("corpusId")
        if type(corpus_id) is not int or corpus_id not in corpus_ids:
            continue
        external_ids = item.get("externalIds")
        if not isinstance(external_ids, dict):
            external_ids = {}
        year = item.get("year")
        if type(year) is not int:
            year = None
        citation_count = item.get("citationCount")
        if type(citation_count) is not int or citation_count < 0:
            citation_count = None
        metadata[corpus_id] = {
            "doi": normalize_api_doi(external_ids.get("DOI")),
            "year": year,
            "venue": optional_api_text(item.get("venue"), 500),
            "cited_by_count": citation_count,
            "url": safe_https_url(item.get("url")),
        }
    return metadata


def _with_snippet_metadata(
    record: SourceRecord, metadata: dict[str, Any] | None
) -> SourceRecord:
    if metadata is None:
        return replace(record, credibility_unknown=True)
    doi = metadata["doi"]
    return replace(
        record,
        doi=doi,
        year=metadata["year"],
        venue=metadata["venue"],
        cited_by_count=metadata["cited_by_count"],
        url=metadata["url"],
        credibility_unknown=False,
        snippet_doi_resolved=doi is not None,
    )


def search_with_snippets(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    key_configured = bool(settings.semantic_scholar_api_key.strip())
    if not key_configured:
        return []
    with _claim_delay_budget():
        paper_records: list[SourceRecord] = []
        paper_error: SourceUnavailableError | None = None
        try:
            paper_records = search(clean_query, clean_limit)
        except SourceUnavailableError as error:
            paper_error = error
            logger.warning(
                "Semantic Scholar paper search failed (%s)",
                type(error).__name__,
            )
            if _trips_session_circuit(error):
                raise

        if not settings.semantic_scholar_snippets_enabled:
            return paper_records

        try:
            snippets = search_snippets(clean_query, clean_limit)
        except SourceUnavailableError as error:
            logger.warning(
                "Semantic Scholar snippet search failed (%s)",
                type(error).__name__,
            )
            if _trips_session_circuit(error):
                raise
            if paper_records:
                return paper_records
            if paper_error is not None:
                raise paper_error
            raise

        if not snippets:
            return paper_records
        corpus_ids = list(
            dict.fromkeys(
                int(record.external_id.partition(":")[2])
                for record in snippets
                if record.external_id.startswith("CorpusId:")
                and record.external_id.partition(":")[2].isdigit()
            )
        )
        try:
            metadata_by_id = _lookup_snippet_metadata(corpus_ids)
        except SourceUnavailableError as error:
            logger.warning(
                "Semantic Scholar snippet metadata lookup failed (%s)",
                type(error).__name__,
            )
            if _trips_session_circuit(error):
                raise
            metadata_by_id = {}

        enriched_snippets = []
        for record in snippets:
            suffix = record.external_id.partition(":")[2]
            metadata = (
                metadata_by_id.get(int(suffix))
                if record.external_id.startswith("CorpusId:")
                and suffix.isdigit()
                else None
            )
            if metadata is None:
                enriched_snippets.append(
                    replace(record, credibility_unknown=True)
                )
            else:
                enriched_snippets.append(
                    _with_snippet_metadata(record, metadata)
                )
        return [*paper_records, *enriched_snippets]


def search(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    with _claim_delay_budget():
        payload = request_json(
            "semantic_scholar",
            SEMANTIC_SCHOLAR_SEARCH_URL,
            params={
                "query": clean_query,
                "limit": clean_limit,
                "fields": _FIELDS,
            },
            headers=_api_headers(),
            before_request=_wait_for_semantic_request,
            max_attempts=2,
            timeout_seconds=1.5,
            deadline_safety_seconds=0.5,
            max_read_idle_seconds=0.25,
            retry_delay_cap_seconds=2.0,
            retry_status_codes={429},
        )
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]
