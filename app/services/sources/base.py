from __future__ import annotations

import json
import logging
import math
import re
import time
import threading
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any, Callable, Literal, Mapping
from urllib.parse import urlsplit

import httpx

from ...config import settings
from ..retrieval_limits import source_request_limiter

SourceApi = Literal["crossref", "openalex", "semantic_scholar", "europe_pmc"]
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_RETRIES = 2
MAX_RETRY_AFTER_SECONDS = 30
_TIMEOUT_SECONDS = 10.0
_REQUEST_DIAGNOSTICS_LOCAL = threading.local()
_MAX_QUERY_LENGTH = 1000
_ALLOWED_HOSTS: dict[str, set[str]] = {
    "crossref": {"api.crossref.org"},
    "openalex": {"api.openalex.org"},
    "semantic_scholar": {"api.semanticscholar.org"},
    "europe_pmc": {"www.ebi.ac.uk"},
}
_DOI_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+\Z", re.IGNORECASE)

# httpx logs full request URLs at INFO, which can contain private keys and
# claim-derived search text.
logging.getLogger("httpx").setLevel(logging.WARNING)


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
    is_snippet: bool = False
    credibility_unknown: bool = False
    title_match_identity: bool = False
    snippet_doi_resolved: bool = False
    snippet_kind: str | None = None
    snippet_section: str | None = None


class SourceUnavailableError(RuntimeError):
    def __init__(
        self,
        source_api: SourceApi,
        reason: str,
        status_code: int | None = None,
        *,
        retry_attempted: bool = False,
        safe_detail: Literal["rate limit", "budget", "unclassified"] | None = None,
    ) -> None:
        self.source_api = source_api
        self.reason = reason
        self.status_code = status_code
        self.retry_attempted = retry_attempted
        self.safe_detail = safe_detail
        super().__init__(f"{source_api} unavailable: {reason}")


@dataclass
class RequestDiagnostics:
    seconds: float = 0.0
    attempts: int = 0
    status_codes: list[int | None] = field(default_factory=list)
    backoff_seconds: float = 0.0
    safe_error_detail: str | None = None
    started_monotonic: float = 0.0
    finished_monotonic: float = 0.0


def take_request_diagnostics() -> list[RequestDiagnostics]:
    diagnostics = getattr(_REQUEST_DIAGNOSTICS_LOCAL, "items", [])
    _REQUEST_DIAGNOSTICS_LOCAL.items = []
    return list(diagnostics)


def set_request_deadline(deadline_monotonic: float | None) -> None:
    _REQUEST_DIAGNOSTICS_LOCAL.deadline = deadline_monotonic


def get_request_deadline() -> float | None:
    return getattr(_REQUEST_DIAGNOSTICS_LOCAL, "deadline", None)


def clear_request_deadline() -> None:
    _REQUEST_DIAGNOSTICS_LOCAL.deadline = None


def _record_request_diagnostic(
    diagnostic: RequestDiagnostics, started_at: float
) -> None:
    diagnostic.finished_monotonic = time.monotonic()
    diagnostic.seconds = diagnostic.finished_monotonic - started_at
    items = getattr(_REQUEST_DIAGNOSTICS_LOCAL, "items", [])
    items.append(diagnostic)
    _REQUEST_DIAGNOSTICS_LOCAL.items = items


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


def _openalex_error_detail(response: httpx.Response) -> str:
    body = bytearray()
    try:
        for chunk in response.iter_bytes():
            remaining = 2048 - len(body)
            if remaining <= 0:
                break
            body.extend(chunk[:remaining])
            if len(body) >= 2048:
                break
    except httpx.RequestError:
        return "unclassified"
    text = bytes(body).decode("utf-8", errors="ignore").casefold()
    if any(
        phrase in text
        for phrase in (
            "budget",
            "daily limit",
            "quota exceeded",
            "credits exhausted",
        )
    ):
        return "budget"
    if any(
        phrase in text
        for phrase in ("rate limit", "too many requests", "throttl")
    ):
        return "rate limit"
    return "unclassified"


def request_json(
    source_api: SourceApi,
    url: str,
    *,
    params: Mapping[str, str | int],
    headers: Mapping[str, str] | None = None,
    before_request: Callable[[], None] | None = None,
    method: Literal["GET", "POST"] = "GET",
    json_body: Any = None,
    max_attempts: int = MAX_RETRIES + 1,
    timeout_seconds: float = _TIMEOUT_SECONDS,
    deadline_monotonic: float | None = None,
    deadline_safety_seconds: float = 0.0,
    max_read_idle_seconds: float | None = None,
    retry_delay_cap_seconds: float | None = None,
    retry_status_codes: set[int] | None = None,
) -> Any:
    if deadline_monotonic is None:
        deadline_monotonic = getattr(
            _REQUEST_DIAGNOSTICS_LOCAL,
            "deadline",
            None,
        )
    _validate_endpoint(source_api, url)
    if method not in {"GET", "POST"}:
        raise ValueError("Unsupported HTTP method")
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

    if type(max_attempts) is not int or not 1 <= max_attempts <= MAX_RETRIES + 1:
        raise SourceUnavailableError(source_api, "invalid retry configuration")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise SourceUnavailableError(source_api, "invalid timeout configuration")
    if (
        isinstance(deadline_safety_seconds, bool)
        or not isinstance(deadline_safety_seconds, (int, float))
        or not math.isfinite(deadline_safety_seconds)
        or deadline_safety_seconds < 0
    ):
        raise SourceUnavailableError(source_api, "invalid timeout configuration")
    if max_read_idle_seconds is not None and (
        isinstance(max_read_idle_seconds, bool)
        or not isinstance(max_read_idle_seconds, (int, float))
        or not math.isfinite(max_read_idle_seconds)
        or max_read_idle_seconds <= 0
    ):
        raise SourceUnavailableError(source_api, "invalid timeout configuration")

    started_at = time.monotonic()
    diagnostic = RequestDiagnostics(started_monotonic=started_at)
    with create_http_client() as client:
        effective_timeout = timeout_seconds
        if deadline_monotonic is not None:
            effective_timeout = min(
                effective_timeout,
                max(
                    0.001,
                    deadline_monotonic
                    - time.monotonic()
                    - deadline_safety_seconds,
                ),
            )
        read_timeout = (
            min(float(effective_timeout), float(max_read_idle_seconds))
            if max_read_idle_seconds is not None
            else float(effective_timeout)
        )
        client.timeout = httpx.Timeout(
            connect=float(effective_timeout),
            read=read_timeout,
            write=float(effective_timeout),
            pool=float(effective_timeout),
        )
        client.headers.pop("user-agent", None)
        for attempt in range(max_attempts):
            try:
                if deadline_monotonic is not None:
                    remaining = deadline_monotonic - time.monotonic()
                    if remaining <= deadline_safety_seconds:
                        raise SourceUnavailableError(
                            source_api,
                            "request deadline exceeded",
                            diagnostic.status_codes[-1]
                            if diagnostic.status_codes
                            else None,
                            retry_attempted=(attempt > 0),
                        )
                if deadline_monotonic is None:
                    source_request_limiter.wait()
                else:
                    try:
                        source_request_limiter.wait(deadline_monotonic)
                    except TypeError:
                        source_request_limiter.wait()
                if before_request is not None:
                    before_request()
                if deadline_monotonic is not None:
                    remaining = deadline_monotonic - time.monotonic()
                    if remaining <= deadline_safety_seconds:
                        raise TimeoutError("request deadline exceeded")
                    effective_timeout = min(
                        float(timeout_seconds),
                        remaining - deadline_safety_seconds,
                    )
                    read_timeout = (
                        min(effective_timeout, float(max_read_idle_seconds))
                        if max_read_idle_seconds is not None
                        else effective_timeout
                    )
                    client.timeout = httpx.Timeout(
                        connect=effective_timeout,
                        read=read_timeout,
                        write=effective_timeout,
                        pool=effective_timeout,
                    )
                diagnostic.attempts += 1
                retry_delay: float | None = None
                with client.stream(
                    method,
                    url,
                    params=params,
                    headers=request_headers,
                    json=json_body,
                ) as response:
                    status = response.status_code
                    diagnostic.status_codes.append(status)
                    if (
                        source_api == "openalex"
                        and status in {401, 402, 403, 429}
                    ):
                        detail = (
                            _openalex_error_detail(response)
                            if status == 429
                            else "budget"
                        )
                        raise SourceUnavailableError(
                            source_api,
                            "openalex_budget",
                            status,
                            safe_detail=detail,
                        )
                    if status == 429 or 500 <= status <= 599:
                        if (
                            retry_status_codes is not None
                            and status not in retry_status_codes
                        ):
                            raise SourceUnavailableError(
                                source_api,
                                f"HTTP {status}",
                                status,
                            )
                        if attempt == max_attempts - 1:
                            raise SourceUnavailableError(
                                source_api,
                                f"HTTP {status}",
                                status,
                                retry_attempted=(attempt > 0),
                            )
                        try:
                            retry_delay = _backoff_seconds(
                                attempt, response.headers.get("Retry-After")
                            )
                        except ValueError as exc:
                            raise SourceUnavailableError(
                                source_api, "retry delay exceeds safe limit", status
                            ) from exc
                        if retry_delay_cap_seconds is not None:
                            retry_delay = min(retry_delay, retry_delay_cap_seconds)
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
                            if (
                                deadline_monotonic is not None
                                and time.monotonic() >= deadline_monotonic
                            ):
                                raise SourceUnavailableError(
                                    source_api,
                                    "request deadline exceeded",
                                    status,
                                    retry_attempted=(attempt > 0),
                                )
                            if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                                raise SourceUnavailableError(
                                    source_api, "response exceeds 2 MB limit", status
                                )
                            body.extend(chunk)
                        try:
                            payload = json.loads(body)
                            _record_request_diagnostic(diagnostic, started_at)
                            return payload
                        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                            raise SourceUnavailableError(
                                source_api, "invalid JSON response", status
                            ) from exc
                if retry_delay is not None:
                    if deadline_monotonic is not None:
                        remaining = deadline_monotonic - time.monotonic()
                        if retry_delay > remaining:
                            raise SourceUnavailableError(
                                source_api,
                                "request deadline exceeded",
                                diagnostic.status_codes[-1] if diagnostic.status_codes else None,
                                retry_attempted=True,
                            )
                    diagnostic.backoff_seconds += retry_delay
                    time.sleep(retry_delay)
            except TimeoutError:
                _record_request_diagnostic(diagnostic, started_at)
                raise SourceUnavailableError(
                    source_api,
                    "request deadline exceeded",
                    diagnostic.status_codes[-1]
                    if diagnostic.status_codes
                    else None,
                    retry_attempted=(attempt > 0),
                ) from None
            except SourceUnavailableError as error:
                diagnostic.safe_error_detail = error.safe_detail
                _record_request_diagnostic(diagnostic, started_at)
                raise
            except httpx.RequestError as exc:
                if attempt == max_attempts - 1:
                    _record_request_diagnostic(diagnostic, started_at)
                    raise SourceUnavailableError(
                        source_api, "network request failed"
                    ) from None
                if retry_status_codes is None:
                    time.sleep(0.25 * (2**attempt))
                else:
                    _record_request_diagnostic(diagnostic, started_at)
                    raise SourceUnavailableError(
                        source_api, "network request failed"
                    ) from None
    raise SourceUnavailableError(source_api, "retry limit exceeded")
