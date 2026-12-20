from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any, Callable, Literal, Mapping
from urllib.parse import urlsplit

import httpx

from ...config import settings

SourceApi = Literal["crossref", "openalex", "semantic_scholar", "europe_pmc"]
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_RETRIES = 2
MAX_RETRY_AFTER_SECONDS = 30
_TIMEOUT_SECONDS = 10.0
_MAX_QUERY_LENGTH = 1000
_ALLOWED_HOSTS: dict[str, set[str]] = {
    "crossref": {"api.crossref.org"},
    "openalex": {"api.openalex.org"},
    "semantic_scholar": {"api.semanticscholar.org"},
    "europe_pmc": {"www.ebi.ac.uk"},
}
_DOI_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+\Z", re.IGNORECASE)


@dataclass(frozen=True)
class SourceRecord:
    source_api: SourceApi
    external_id: str
    title: str
    authors: list[str]
    institution: str | None = None
    venue: str | None = None
    year: int | None = None
    doi: str | None = None
    url: str | None = None
    abstract: str | None = None
    cited_by_count: int | None = None
    is_retracted: bool | None = None
    work_type: str | None = None
    also_found_in: list[SourceApi] = field(default_factory=list)


class SourceUnavailableError(RuntimeError):
    def __init__(
        self, source_api: SourceApi, reason: str, status_code: int | None = None
    ) -> None:
        self.source_api = source_api
        self.reason = reason
        self.status_code = status_code
        super().__init__(f"{source_api} unavailable: {reason}")


def sanitize_api_text(value: str, max_length: int) -> str:
    decoded = value.encode("utf-8", errors="replace").decode("utf-8")
    cleaned = "".join(
        " " if unicodedata.category(character) == "Cc" else character
        for character in decoded
    )
    return re.sub(r"\s+", " ", cleaned).strip()[:max_length].strip()


def optional_api_text(value: Any, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = sanitize_api_text(value, max_length)
    return cleaned or None


class _MarkupTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def strip_markup_text(value: Any, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    parser = _MarkupTextExtractor()
    parser.feed(value)
    parser.close()
    plain_text = sanitize_api_text(" ".join(parser.parts), max_length)
    return plain_text or None


def safe_https_url(value: Any) -> str | None:
    cleaned = optional_api_text(value, 2048)
    if cleaned is None:
        return None
    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None
    if (
        parsed.scheme.casefold() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    return cleaned


def validate_doi(doi: str) -> str:
    if (
        not isinstance(doi, str)
        or len(doi) > 255
        or ".." in doi
        or "?" in doi
        or "#" in doi
        or "\\" in doi
        or doi != doi.strip()
        or not _DOI_PATTERN.fullmatch(doi)
    ):
        raise ValueError("Invalid DOI")
    return doi


def normalize_api_doi(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value
    for prefix in (
        "https://doi.org/",
        "http://doi.org/",
        "https://dx.doi.org/",
        "http://dx.doi.org/",
    ):
        if candidate.startswith(prefix):
            candidate = candidate[len(prefix) :]
            break
    try:
        return validate_doi(candidate)
    except ValueError:
        return None


def validate_search_args(query: str, limit: int) -> tuple[str, int]:
    if not isinstance(query, str):
        raise TypeError("query must be text")
    clean_query = sanitize_api_text(query, _MAX_QUERY_LENGTH)
    if not clean_query:
        raise ValueError("query must not be empty")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    return clean_query, limit


def add_mailto(params: dict[str, str | int]) -> None:
    email = settings.contact_email.strip()
    if not email:
        return
    if "\r" in email or "\n" in email:
        raise ValueError("CONTACT_EMAIL must not contain line breaks")
    params["mailto"] = email


def create_http_client() -> httpx.Client:
    client = httpx.Client(timeout=_TIMEOUT_SECONDS, follow_redirects=False)
    client.headers.pop("user-agent", None)
    return client


def _validate_endpoint(source_api: SourceApi, url: str) -> None:
    try:
        parsed = urlsplit(url)
    except ValueError as exc:
        raise SourceUnavailableError(source_api, "invalid endpoint") from exc
    if (
        parsed.scheme.casefold() != "https"
        or parsed.hostname not in _ALLOWED_HOSTS.get(source_api, set())
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise SourceUnavailableError(source_api, "invalid endpoint")


def _backoff_seconds(attempt: int, retry_after: str | None) -> float:
    if retry_after:
        try:
            delay = float(retry_after)
        except ValueError:
            try:
                retry_time = parsedate_to_datetime(retry_after)
                if retry_time.tzinfo is None:
                    retry_time = retry_time.replace(tzinfo=timezone.utc)
                delay = (retry_time - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                delay = -1
        if delay >= 0:
            if delay > MAX_RETRY_AFTER_SECONDS:
                raise ValueError("Retry-After exceeds the maximum wait")
            return delay
    return 0.25 * (2**attempt)


def request_json(
    source_api: SourceApi,
    url: str,
    *,
    params: Mapping[str, str | int],
    headers: Mapping[str, str] | None = None,
    before_request: Callable[[], None] | None = None,
) -> Any:
    _validate_endpoint(source_api, url)
    request_headers: dict[str, str] = {}
    email = settings.contact_email.strip()
    if email and source_api in {"crossref", "openalex"}:
        if "\r" in email or "\n" in email:
            raise ValueError("CONTACT_EMAIL must not contain line breaks")
        request_headers["User-Agent"] = f"VerifAI/0.1 (mailto:{email})"
    if headers:
        for name, value in headers.items():
            if (
                not isinstance(name, str)
                or not isinstance(value, str)
                or not name.isascii()
                or not value.isascii()
                or any(
                    ord(character) < 32 or ord(character) > 126
                    for character in name
                )
                or any(
                    ord(character) < 32 or ord(character) > 126
                    for character in value
                )
            ):
                raise ValueError("Invalid request header")
            request_headers[name] = value

    with create_http_client() as client:
        client.headers.pop("user-agent", None)
        for attempt in range(MAX_RETRIES + 1):
            try:
                if before_request is not None:
                    before_request()
                retry_delay: float | None = None
                with client.stream(
                    "GET", url, params=params, headers=request_headers
                ) as response:
                    status = response.status_code
                    if status == 429 or 500 <= status <= 599:
                        if attempt == MAX_RETRIES:
                            raise SourceUnavailableError(
                                source_api, f"HTTP {status}", status
                            )
                        try:
                            retry_delay = _backoff_seconds(
                                attempt, response.headers.get("Retry-After")
                            )
                        except ValueError as exc:
                            raise SourceUnavailableError(
                                source_api, "retry delay exceeds safe limit", status
                            ) from exc
                    elif not 200 <= status < 300:
                        raise SourceUnavailableError(
                            source_api, f"HTTP {status}", status
                        )
                    else:
                        content_length = response.headers.get("Content-Length")
                        if content_length:
                            try:
                                if int(content_length) > MAX_RESPONSE_BYTES:
                                    raise SourceUnavailableError(
                                        source_api, "response exceeds 2 MB limit", status
                                    )
                            except ValueError:
                                pass
                        body = bytearray()
                        for chunk in response.iter_bytes():
                            if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                                raise SourceUnavailableError(
                                    source_api, "response exceeds 2 MB limit", status
                                )
                            body.extend(chunk)
                        try:
                            return json.loads(body)
                        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                            raise SourceUnavailableError(
                                source_api, "invalid JSON response", status
                            ) from exc
                if retry_delay is not None:
                    time.sleep(retry_delay)
            except SourceUnavailableError:
                raise
            except httpx.RequestError as exc:
                if attempt == MAX_RETRIES:
                    raise SourceUnavailableError(
                        source_api, "network request failed"
                    ) from exc
                time.sleep(0.25 * (2**attempt))
    raise SourceUnavailableError(source_api, "retry limit exceeded")
