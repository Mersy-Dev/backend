from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from .base import (
    SourceRecord,
    SourceUnavailableError,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    strip_markup_text,
    validate_search_args,
)

EUROPE_PMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000
_SOURCE_PATTERN = re.compile(r"[A-Za-z0-9]{1,12}\Z")
_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")


def _authors(value: Any) -> list[str]:
    author_string = optional_api_text(value, 2000)
    if author_string is None:
        return []
    return [
        author
        for part in re.split(r";\s*|,\s*", author_string)
        if (author := optional_api_text(part, 200))
    ]


def _year(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r"\d{4}", value.strip()):
        return int(value.strip())
    return None


def _external_id(source: Any, record_id: Any, pmid: Any) -> str | None:
    clean_source = optional_api_text(source, 12)
    clean_id = optional_api_text(record_id, 100)
    clean_pmid = optional_api_text(pmid, 100)
    if (
        clean_source
        and _SOURCE_PATTERN.fullmatch(clean_source)
        and clean_id
        and _ID_PATTERN.fullmatch(clean_id)
    ):
        return f"{clean_source}:{clean_id}"
    if clean_pmid and _ID_PATTERN.fullmatch(clean_pmid):
        return f"MED:{clean_pmid}"
    if clean_id and _ID_PATTERN.fullmatch(clean_id):
        return clean_id
    return None


def _record_url(item: dict[str, Any]) -> str | None:
    full_text_urls = item.get("fullTextUrlList")
    if isinstance(full_text_urls, dict):
        urls = full_text_urls.get("fullTextUrl")
        if isinstance(urls, list):
            for entry in urls:
                if isinstance(entry, dict):
                    url = safe_https_url(entry.get("url"))
                    if url:
                        return url

    source = optional_api_text(item.get("source"), 12)
    record_id = optional_api_text(item.get("id"), 100)
    if (
        source
        and _SOURCE_PATTERN.fullmatch(source)
        and record_id
        and _ID_PATTERN.fullmatch(record_id)
    ):
        return (
            "https://europepmc.org/article/"
            f"{quote(source, safe='')}/{quote(record_id, safe='')}"
        )
    return None


def _is_retracted(value: Any) -> bool:
    if not isinstance(value, list):
        return False
    return any(
        isinstance(entry, str) and "retract" in entry.casefold()
        for entry in value
    )


def _parse_item(item: Any) -> SourceRecord | None:
    if not isinstance(item, dict):
        return None
    title = optional_api_text(item.get("title"), _TITLE_LIMIT)
    if title is None:
        return None

    external_id = _external_id(
        item.get("source"), item.get("id"), item.get("pmid")
    )
    if external_id is None:
        return None

    cited_by_count = item.get("citedByCount")
    if type(cited_by_count) is not int or cited_by_count < 0:
        cited_by_count = None
    return SourceRecord(
        source_api="europe_pmc",
        external_id=external_id,
        title=title,
        authors=_authors(item.get("authorString")),
        venue=optional_api_text(item.get("journalTitle"), 500),
        year=_year(item.get("pubYear")),
        doi=normalize_api_doi(item.get("doi")),
        url=_record_url(item),
        abstract=strip_markup_text(item.get("abstractText"), _ABSTRACT_LIMIT),
        cited_by_count=cited_by_count,
        is_retracted=_is_retracted(item.get("pubTypeList")),
        work_type=optional_api_text(item.get("pubType"), 100),
    )


def _results(payload: Any) -> list[Any]:
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("resultList"), dict)
        or not isinstance(payload["resultList"].get("result"), list)
    ):
        raise SourceUnavailableError("europe_pmc", "invalid response shape")
    return payload["resultList"]["result"]


def search(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    params: dict[str, str | int] = {
        "query": clean_query,
        "format": "json",
        "resultType": "core",
        "pageSize": clean_limit,
    }
    payload = request_json(
        "europe_pmc",
        EUROPE_PMC_SEARCH_URL,
        params=params,
    )
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]
