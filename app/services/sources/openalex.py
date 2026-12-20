from typing import Any

from .base import (
    SourceRecord,
    SourceUnavailableError,
    add_mailto,
    normalize_api_doi,
    optional_api_text,
    request_json,
    safe_https_url,
    sanitize_api_text,
    validate_doi,
    validate_search_args,
)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
_SELECT_FIELDS = (
    "id,doi,title,authorships,primary_location,publication_year,cited_by_count,"
    "is_retracted,type,abstract_inverted_index"
)
_TITLE_LIMIT = 500
_ABSTRACT_LIMIT = 5000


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
        work_type=optional_api_text(item.get("type"), 100),
    )


def _results(payload: Any) -> list[Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise SourceUnavailableError("openalex", "invalid response shape")
    return payload["results"]


def _params() -> dict[str, str | int]:
    params: dict[str, str | int] = {"select": _SELECT_FIELDS}
    add_mailto(params)
    return params


def search(query: str, limit: int = 5) -> list[SourceRecord]:
    clean_query, clean_limit = validate_search_args(query, limit)
    params = _params()
    params.update({"search": clean_query, "per-page": clean_limit})
    payload = request_json("openalex", OPENALEX_WORKS_URL, params=params)
    records = [_parse_item(item) for item in _results(payload)]
    return [record for record in records if record is not None][:clean_limit]


def get_by_doi(doi: str) -> SourceRecord | None:
    valid_doi = validate_doi(doi)
    params = _params()
    params.update(
        {"filter": f"doi:https://doi.org/{valid_doi}", "per-page": 1}
    )
    payload = request_json("openalex", OPENALEX_WORKS_URL, params=params)
    records = [_parse_item(item) for item in _results(payload)]
    return next((record for record in records if record is not None), None)
