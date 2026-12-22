import logging
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from ...config import settings
from .base import (
    SourceRecord,
    SourceUnavailableError,
    add_mailto,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    sanitize_api_text,
    sanitize_api_text,
    validate_doi,
    validate_search_args,
)
from .work_types import normalize_source_work_type

logger = logging.getLogger(__name__)
OPENALEX_WORKS_URL = "https://api.openalex.org/works"
_SELECT_FIELDS = (
    "id,doi,title,authorships,primary_location,publication_year,cited_by_count,"
    "is_retracted,type,abstract_inverted_index"
)
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000
_SEMANTIC_MAX_TEXT_LENGTH = 2000
_MAX_FILTER_OR_VALUES = 100
_MAX_ENRICHMENT_BATCH_VALUES = 20
_semantic_lock = threading.Lock()
_semantic_last_request = 0.0
_cost_state = threading.local()
_request_guard: ContextVar[Callable[[], None] | None] = ContextVar(
    "openalex_request_guard",
    default=None,
)
CostObserver = Callable[[float], None]


@contextmanager
def request_guard(guard: Callable[[], None]):
    token = _request_guard.set(guard)
    try:
        yield
    finally:
        _request_guard.reset(token)


def reconstruct_abstract(inverted_index: Any) -> str | None:
    if not isinstance(inverted_index, dict):
        return None
    tokens_by_position: dict[int, str] = {}
    for word, positions in inverted_index.items():
        token = optional_api_text(word, 500)
        if token is None or not isinstance(positions, list):
            continue
        for position in positions:
            if type(position) is int and position >= 0:
                tokens_by_position.setdefault(position, token)
    if not tokens_by_position:
        return None
    text = " ".join(
        tokens_by_position[position] for position in sorted(tokens_by_position)
    )
    abstract = sanitize_api_text(text, _ABSTRACT_LIMIT)
    return abstract or None


def _authors_and_institution(authorships: Any) -> tuple[list[str], str | None]:
    authors: list[str] = []
    institutions: list[str] = []
    if not isinstance(authorships, list):
        return authors, None
    for authorship in authorships:
        if not isinstance(authorship, dict):
            continue
        author = authorship.get("author")
        if isinstance(author, dict):
            name = optional_api_text(author.get("display_name"), 200)
            if name:
                authors.append(name)
        author_institutions = authorship.get("institutions")
        if isinstance(author_institutions, list):
            for institution in author_institutions:
                if isinstance(institution, dict):
                    name = optional_api_text(institution.get("display_name"), 500)
                    if name and name not in institutions:
                        institutions.append(name)
    return authors, institutions[0] if institutions else None


def _parse_item(item: Any) -> SourceRecord | None:
    if not isinstance(item, dict):
        return None
    title = optional_api_text(item.get("title"), _TITLE_LIMIT)
    if title is None:
        return None

    doi = normalize_api_doi(item.get("doi"))
    external_id = optional_api_text(item.get("id"), 500) or doi
    if external_id is None:
        return None

    authors, institution = _authors_and_institution(item.get("authorships"))
    location = item.get("primary_location")
    if not isinstance(location, dict):
        location = {}
    source = location.get("source")
    if not isinstance(source, dict):
        source = {}
    venue = optional_api_text(source.get("display_name"), 500)
    url = safe_https_url(location.get("landing_page_url"))
    if url is None:
        url = safe_https_url(item.get("id"))

    year = item.get("publication_year")
    if type(year) is not int:
        year = None
    cited_by_count = item.get("cited_by_count")
    if type(cited_by_count) is not int:
        cited_by_count = None
    is_retracted = item.get("is_retracted")
    if type(is_retracted) is not bool:
        is_retracted = None

    return SourceRecord(
        source_api="openalex",
        external_id=external_id,
        title=title,
        authors=authors,
        institution=institution,
        venue=venue,
        year=year,
        doi=doi,
        url=url,
        abstract=reconstruct_abstract(item.get("abstract_inverted_index")),
        cited_by_count=cited_by_count,
        is_retracted=is_retracted,
        work_type=normalize_source_work_type(
            "openalex", optional_api_text(item.get("type"), 100)
        ),
    )


def _results(payload: Any) -> list[Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise SourceUnavailableError("openalex", "invalid response shape")
    return payload["results"]


def _params() -> dict[str, str | int]:
    params: dict[str, str | int] = {"select": _SELECT_FIELDS}
    add_mailto(params)
    api_key = settings.openalex_api_key.strip()
    if api_key:
        params["api_key"] = api_key
    return params


def _notify_cost(payload: Any, on_cost: CostObserver | None) -> None:
    cost: Any = None
    if isinstance(payload, dict):
        meta = payload.get("meta")
        if isinstance(meta, dict):
            cost = meta.get("cost_usd")
    if type(cost) in {int, float} and cost >= 0:
        _cost_state.last_cost_usd = (
            (getattr(_cost_state, "last_cost_usd", None) or 0.0)
            + float(cost)
        )
        logger.debug("OpenAlex API cost USD: %.6f", cost)
        if on_cost is not None:
            on_cost(float(cost))


def last_request_cost_usd() -> float | None:
    value = getattr(_cost_state, "last_cost_usd", None)
    return float(value) if type(value) in {int, float} else None


def reset_last_request_cost() -> None:
    _cost_state.last_cost_usd = None


def _request(
    params: dict[str, str | int],
    *,
    before_request: Callable[[], None] | None = None,
    on_cost: CostObserver | None = None,
) -> Any:
    guard = _request_guard.get()

    def before() -> None:
        if guard is not None:
            guard()
        if before_request is not None:
            before_request()

    try:
        payload = request_json(
            "openalex",
            OPENALEX_WORKS_URL,
            params=params,
            before_request=before,
        )
    except SourceUnavailableError as error:
        if error.reason == "openalex_budget":
            logger.warning("OpenAlex budget unavailable; skipping remaining requests")
        raise
    _notify_cost(payload, on_cost)
    return payload


def search(
    query: str,
    limit: int = 5,
    *,
    on_cost: CostObserver | None = None,
) -> list[SourceRecord]:
    reset_last_request_cost()
    clean_query, clean_limit = validate_search_args(query, limit)
    params = _params()
    params.update({"search": clean_query, "per-page": clean_limit})
    payload = _request(params, on_cost=on_cost)
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]


def semantic_search(
    text: str,
    limit: int = 10,
    *,
    on_cost: CostObserver | None = None,
) -> list[SourceRecord]:
    reset_last_request_cost()
    if not isinstance(text, str):
        raise TypeError("query must be text")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    clean_limit = limit
    clean_text = sanitize_api_text(text, _SEMANTIC_MAX_TEXT_LENGTH)
    if not clean_text:
        return []
    params = _params()
    params.update({"search.semantic": clean_text, "per-page": clean_limit})

    def throttle() -> None:
        global _semantic_last_request
        with _semantic_lock:
            elapsed = time.monotonic() - _semantic_last_request
            if elapsed < 1.0:
                time.sleep(1.0 - elapsed)
            _semantic_last_request = time.monotonic()

    payload = _request(params, before_request=throttle, on_cost=on_cost)
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]


def get_by_doi(
    doi: str,
    *,
    on_cost: CostObserver | None = None,
) -> SourceRecord | None:
    reset_last_request_cost()
    valid_doi = validate_doi(doi)
    params = _params()
    params.update(
        {"filter": f"doi:https://doi.org/{valid_doi}", "per-page": 1}
    )
    payload = _request(params, on_cost=on_cost)
    records = [_parse_item(item) for item in _results(payload)]
    return next((record for record in records if record is not None), None)


def get_by_dois(
    dois: list[str],
    *,
    on_cost: CostObserver | None = None,
) -> list[SourceRecord]:
    reset_last_request_cost()
    validated_dois: list[str] = []
    seen: set[str] = set()
    for doi in dois:
        normalized = normalize_api_doi(doi)
        if normalized is None or normalized.casefold() in seen:
            continue
        seen.add(normalized.casefold())
        validated_dois.append(normalized)
        if len(validated_dois) == 40:
            break
    if not validated_dois:
        return []

    parsed_records: list[SourceRecord] = []
    for start in range(0, len(validated_dois), _MAX_ENRICHMENT_BATCH_VALUES):
        batch = validated_dois[
            start : start + _MAX_ENRICHMENT_BATCH_VALUES
        ]
        if len(batch) > _MAX_FILTER_OR_VALUES:
            raise ValueError("OpenAlex DOI filter exceeds the documented limit")
        params = _params()
        params.update(
            {
                "filter": f"doi:{'|'.join(batch)}",
                "per-page": len(batch),
            }
        )
        payload = _request(params, on_cost=on_cost)
        parsed_records = [
            *_records_from_payload(payload),
            *parsed_records,
        ]
    return parsed_records


def _records_from_payload(payload: Any) -> list[SourceRecord]:
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None]
