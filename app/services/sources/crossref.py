from typing import Any
from urllib.parse import quote

from .base import (
    SourceRecord,
    SourceUnavailableError,
    add_mailto,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    strip_markup_text,
    validate_doi,
    validate_search_args,
)
from .work_types import normalize_source_work_type

CROSSREF_WORKS_URL = "https://api.crossref.org/works"
_SELECT_FIELDS = (
    "DOI,title,author,publisher,container-title,published,issued,URL,abstract,"
    "is-referenced-by-count,type,update-to"
)
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000


def _strip_jats_abstract(value: Any) -> str | None:
    return strip_markup_text(value, _ABSTRACT_LIMIT)


def _first_string(value: Any, max_length: int) -> str | None:
    if not isinstance(value, list):
        return None
    for candidate in value:
        text = optional_api_text(candidate, max_length)
        if text:
            return text
    return None


def _year(item: dict[str, Any]) -> int | None:
    for key in ("published-print", "published-online", "published", "issued"):
        date_value = item.get(key)
        if not isinstance(date_value, dict):
            continue
        date_parts = date_value.get("date-parts")
        if (
            isinstance(date_parts, list)
            and date_parts
            and isinstance(date_parts[0], list)
            and date_parts[0]
            and type(date_parts[0][0]) is int
        ):
            return date_parts[0][0]
    return None


def _parse_item(item: Any) -> SourceRecord | None:
    if not isinstance(item, dict):
        return None
    title = _first_string(item.get("title"), _TITLE_LIMIT)
    if title is None:
        return None

    doi = normalize_api_doi(item.get("DOI"))
    url = safe_https_url(item.get("URL"))
    if url is None and doi is not None:
        url = f"https://doi.org/{quote(doi, safe='')}"
    external_id = doi or url
    if external_id is None:
        return None

    authors: list[str] = []
    author_values = item.get("author")
    if isinstance(author_values, list):
        for author in author_values:
            if not isinstance(author, dict):
                continue
            name = " ".join(
                part
                for part in (
                    optional_api_text(author.get("given"), 200),
                    optional_api_text(author.get("family"), 200),
                    optional_api_text(author.get("name"), 200),
                )
                if part
            )
            if name:
                authors.append(name)

    venue = _first_string(item.get("container-title"), 500)
    publisher = optional_api_text(item.get("publisher"), 500)
    cited_by_count = item.get("is-referenced-by-count")
    if type(cited_by_count) is not int:
        cited_by_count = None

    updates = item.get("update-to")
    is_retracted = (
        any(
            isinstance(update, dict)
            and isinstance(update.get("type"), str)
            and update["type"].casefold() in {"retraction", "retraction-notice"}
            for update in updates
        )
        if isinstance(updates, list)
        else None
    )

    return SourceRecord(
        source_api="crossref",
        external_id=external_id,
        title=title,
        authors=authors,
        institution=publisher,
        venue=venue,
        year=_year(item),
        doi=doi,
        url=url,
        abstract=_strip_jats_abstract(item.get("abstract")),
        cited_by_count=cited_by_count,
        is_retracted=is_retracted,
        work_type=normalize_source_work_type(
            "crossref", optional_api_text(item.get("type"), 100)
        ),
    )


def _items(payload: Any) -> list[Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("message"), dict):
        raise SourceUnavailableError("crossref", "invalid response shape")
    items = payload["message"].get("items")
    if not isinstance(items, list):
        raise SourceUnavailableError("crossref", "invalid response shape")
    return items


def _params() -> dict[str, str | int]:
    params: dict[str, str | int] = {"select": _SELECT_FIELDS}
    add_mailto(params)
    return params


def search(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    params = _params()
    params.update({"query.bibliographic": clean_query, "rows": clean_limit})
    payload = request_json("crossref", CROSSREF_WORKS_URL, params=params)
    records = [_parse_item(item) for item in _items(payload)]
    return [record for record in records if record is not None][:clean_limit]


def get_by_doi(doi: str) -> SourceRecord | None:
    valid_doi = validate_doi(doi)
    url = f"{CROSSREF_WORKS_URL}/{quote(valid_doi, safe='')}"
    try:
        payload = request_json("crossref", url, params=_params())
    except SourceUnavailableError as exc:
        if exc.status_code == 404:
            return None
        raise
    if not isinstance(payload, dict) or not isinstance(payload.get("message"), dict):
        raise SourceUnavailableError("crossref", "invalid response shape")
    return _parse_item(payload["message"])
