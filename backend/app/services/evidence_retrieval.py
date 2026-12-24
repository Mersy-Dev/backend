from __future__ import annotations

import logging
import math
import re
import time
from concurrent.futures import (
    Future,
    ThreadPoolExecutor,
    TimeoutError as FutureTimeoutError,
    wait,
)
from dataclasses import dataclass, field, replace
from threading import Event, Lock
from typing import Any, Callable

import numpy as np

from ..config import settings
from ..ml.embedding_model import embed
from .evidence_dedupe import merge_records, normalized_title, work_identity
from .passages import Passage, extract_passages
from .query_builder import QuerySet, build_queries
from .ranking import (
    PassageRankDiagnostic,
    RankedPassage,
    lexical_overlap_scores,
    prefilter_passages,
    rank_passages,
)
from .source_scoring import score_source
from .retrieval_limits import source_request_limiter
from .sources.base import (
    SourceRecord,
    SourceUnavailableError,
    clear_request_deadline,
    normalize_api_doi,
    set_request_deadline,
    take_request_diagnostics,
)
from .sources.cache import cached_openalex_doi_lookup
from .sources.routing import is_biomedical

SearchFunction = Callable[[str, int], list[SourceRecord]]
EmbedFunction = Callable[[list[str]], np.ndarray]
EnrichmentFunction = Callable[[list[str]], list[SourceRecord]]
SearchObserver = Callable[
    [str, str, bool | None, float, list[SourceRecord]], None
]
CostObserver = Callable[[float], None]
_ENRICHMENT_MINIMUM_REMAINING_SECONDS = 10.0
_HIGH_TITLE_MATCH_THRESHOLD = 0.5
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RankedEvidence:
    record: SourceRecord
    passage: Passage
    relevance: float
    embedding_score: float
    lexical_score: float
    credibility_score: float | None
    credibility_reason: str
    flags: list[str]
    matches_cited_hint: bool
    rank: int
    additional_passages: tuple[Passage, ...] = ()


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[RankedEvidence]
    sources_queried: list[str]
    sources_failed: dict[str, str]
    unavailable: bool


@dataclass
class SemanticScholarSessionCircuit:
    opened: bool = False
    status_code: int | None = None
    reason: str | None = None
    started_at: float = field(default_factory=time.monotonic)

    def should_skip(self) -> bool:
        return self.opened

    def record_failure(self, error: Exception) -> None:
        if self.opened:
            return
        if isinstance(error, SourceUnavailableError):
            is_trigger = (
                error.status_code == 429
                and getattr(error, "retry_attempted", False)
                or error.status_code is not None
                and 500 <= error.status_code <= 599
                or error.reason == "network request failed"
                or error.reason == "timeout"
            )
            if is_trigger:
                self.opened = True
                self.status_code = error.status_code
                self.reason = error.reason


@dataclass(frozen=True)
class WorkRankObservation:
    record: SourceRecord = field(repr=False)
    rank: int
    passage_count: int
    best_relevance: float


@dataclass(frozen=True)
class SourceSearchObservation:
    source_api: str
    query_variant: str
    cache_hit: bool | None
    seconds: float
    records: list[SourceRecord] = field(repr=False)


@dataclass
class RetrievalDiagnostics:
    query_building_seconds: float = 0.0
    source_search_seconds: float = 0.0
    source_searches: list[SourceSearchObservation] = field(default_factory=list)
    enrichment_seconds: float = 0.0
    passage_extraction_seconds: float = 0.0
    embedding_seconds: float = 0.0
    ranking_seconds: float = 0.0
    total_seconds: float = 0.0
    openalex_cost_usd: float | None = None
    passages_before_embedding: int = 0
    passages_after_embedding: int = 0
    semantic_scholar_snippet_works: int = 0
    semantic_scholar_snippet_doi_count: int = 0
    semantic_scholar_status_code: int | None = None
    semantic_scholar_retries: int = 0
    semantic_scholar_seconds: float = 0.0
    queries_started: int = 0
    queries_finished: int = 0
    queries_cut_off: int = 0
    rate_limiter_wait_seconds: float = 0.0
    semantic_throttle_wait_seconds: float = 0.0
    source_request_diagnostics: list[dict[str, Any]] = field(
        default_factory=list
    )
    passages_after_prefilter: list[Passage] = field(default_factory=list, repr=False)
    query_variants: dict[tuple[str, str], str] = field(default_factory=dict)
    merged_records: list[SourceRecord] = field(default_factory=list, repr=False)
    passages: list[Passage] = field(default_factory=list, repr=False)
    passage_rankings: list[PassageRankDiagnostic] = field(
        default_factory=list, repr=False
    )
    work_rankings: list[WorkRankObservation] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def record_source_search(
        self,
        source_api: str,
        query: str,
        cache_hit: bool | None,
        seconds: float,
        records: list[SourceRecord],
    ) -> None:
        observation = SourceSearchObservation(
            source_api=source_api,
            query_variant=self.query_variants.get(
                (source_api, query), "unclassified"
            ),
            cache_hit=cache_hit,
            seconds=seconds,
            records=list(records),
        )
        with self._lock:
            self.source_searches.append(observation)

    def record_openalex_cost(self, cost: float) -> None:
        with self._lock:
            self.openalex_cost_usd = (
                cost
                if self.openalex_cost_usd is None
                else self.openalex_cost_usd + cost
            )
        logger.debug("OpenAlex claim cost USD: %.6f", cost)


def create_default_retrieval_dependencies(
    search_observer: SearchObserver | None = None,
    cost_observer: CostObserver | None = None,
) -> tuple[
    dict[str, SearchFunction], EmbedFunction, EnrichmentFunction
]:
    from .sources import crossref, europe_pmc, openalex, semantic_scholar
    from .sources.cache import cached_search

    modules = {
        "crossref": crossref,
        "openalex": openalex,
        "semantic_scholar": semantic_scholar,
        "europe_pmc": europe_pmc,
    }

    def wrap(
        api_name: str,
        search_fn,
        *,
        cache_name: str | None = None,
        observation_name: str | None = None,
    ) -> SearchFunction:
        def cached(query: str, limit: int) -> list[SourceRecord]:
            cache_hit: bool | None = None
            records: list[SourceRecord] = []
            started_at = time.perf_counter()
            cost_usd: float | None = None

            def run_source_search(search_query: str, search_limit: int):
                if api_name == "openalex":
                    return search_fn(
                        search_query,
                        search_limit,
                    )
                return search_fn(search_query, search_limit)

            def get_cost() -> float | None:
                if api_name != "openalex":
                    return None
                return openalex.last_request_cost_usd()

            def observe_cache_lookup(hit: bool) -> None:
                nonlocal cache_hit
                cache_hit = hit

            try:
                records = cached_search(
                    run_source_search,
                    cache_name or api_name,
                    query,
                    limit,
                    on_cache_lookup=observe_cache_lookup,
                    cost_getter=get_cost if api_name == "openalex" else None,
                    on_cost=cost_observer,
                )
                return records
            finally:
                if search_observer is not None:
                    search_observer(
                        observation_name or api_name,
                        query,
                        cache_hit,
                        time.perf_counter() - started_at,
                        records,
                    )

        return cached

    def enrich(dois: list[str]) -> list[SourceRecord]:
        return cached_openalex_doi_lookup(
            lambda values: openalex.get_by_dois(
                values,
            ),
            dois,
            cost_getter=openalex.last_request_cost_usd,
            on_cost=cost_observer,
        )

    return (
        {
            api_name: wrap(
                api_name,
                (
                    module.search_with_snippets
                    if api_name == "semantic_scholar"
                    else module.search
                ),
                cache_name=(
                    (
                        "semantic_scholar_with_papers"
                        if settings.semantic_scholar_api_key.strip()
                        else "semantic_scholar_snippets"
                    )
                    if api_name == "semantic_scholar"
                    else None
                ),
            )
            for api_name, module in modules.items()
        }
        | {
            "openalex_semantic": wrap(
                "openalex",
                openalex.semantic_search,
                cache_name="openalex-semantic",
                observation_name="openalex_semantic",
            )
        },
        embed,
        enrich,
    )


def _selected_queries(
    queries: QuerySet, claim_text: str, subject: str | None
) -> list[tuple[str, str, str]]:
    selected: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(source_api: str, variant: str, query: str) -> None:
        query_channel = (
            f"{source_api}:{variant}"
            if variant == "semantic"
            else source_api
        )
        key = (query_channel, query)
        if query and key not in seen:
            selected.append((source_api, variant, query))
            seen.add(key)

    if queries.keyword_query:
        add("crossref", "keyword", queries.keyword_query)
        add("openalex", "keyword", queries.keyword_query)
    if queries.generic_query:
        add("crossref", "generic", queries.generic_query)
        add("openalex", "generic", queries.generic_query)
    if queries.natural_query:
        add("crossref", "natural", queries.natural_query)
        add("openalex", "natural", queries.natural_query)
    if settings.openalex_semantic_enabled:
        add("openalex", "semantic", claim_text)
    if queries.keyword_query and settings.semantic_scholar_api_key.strip():
        add("semantic_scholar", "keyword", queries.keyword_query)
    if is_biomedical(claim_text, subject) and queries.keyword_query:
        add("europe_pmc", "keyword", queries.keyword_query)
    return selected


def _fill_missing_metadata(
    record: SourceRecord, enrichment: SourceRecord
) -> SourceRecord:
    has_abstract = bool(record.abstract and record.abstract.strip())
    has_venue = bool(record.venue and record.venue.strip())
    has_work_type = bool(record.work_type and record.work_type.strip())
    return replace(
        record,
        abstract=record.abstract if has_abstract else enrichment.abstract,
        venue=record.venue if has_venue else enrichment.venue,
        cited_by_count=(
            record.cited_by_count
            if record.cited_by_count is not None
            else enrichment.cited_by_count
        ),
        work_type=record.work_type if has_work_type else enrichment.work_type,
    )


def _match_snippets_to_records(
    merged_records: list[SourceRecord],
    snippet_records: list[SourceRecord],
) -> tuple[list[SourceRecord], list[SourceRecord]]:
    matched_snippets: list[SourceRecord] = []
    for snippet in snippet_records:
        title = normalized_title(snippet.title)
        candidates = [
            index
            for index, record in enumerate(merged_records)
            if title and normalized_title(record.title) == title
        ]
        if snippet.doi:
            candidates = [
                index
                for index in candidates
                if normalize_api_doi(merged_records[index].doi)
                == normalize_api_doi(snippet.doi)
            ] or [
                index
                for index, record in enumerate(merged_records)
                if normalize_api_doi(record.doi)
                == normalize_api_doi(snippet.doi)
            ]
        elif snippet.year is not None:
            candidates = [
                index
                for index in candidates
                if merged_records[index].year == snippet.year
            ]
        elif len(candidates) != 1:
            candidates = []

        if len(candidates) != 1:
            matched_snippets.append(snippet)
            continue

        index = candidates[0]
        match = merged_records[index]
        title_match_identity = not (
            snippet.doi or match.doi or snippet.year is not None or match.year is not None
        )
        if title_match_identity:
            merged_records[index] = replace(match, title_match_identity=True)
        matched_snippets.append(
            replace(
                snippet,
                doi=snippet.doi or match.doi,
                year=snippet.year if snippet.year is not None else match.year,
                venue=snippet.venue or match.venue,
                cited_by_count=(
                    snippet.cited_by_count
                    if snippet.cited_by_count is not None
                    else match.cited_by_count
                ),
                work_type=snippet.work_type or match.work_type,
                is_retracted=match.is_retracted,
                credibility_unknown=False,
                title_match_identity=title_match_identity,
                snippet_doi_resolved=(
                    snippet.snippet_doi_resolved
                    or snippet.doi is not None
                    or match.doi is not None
                ),
            )
        )
    return merged_records, matched_snippets


def _enrich_missing_abstracts(
    records: list[SourceRecord],
    enrich_fn: EnrichmentFunction | None,
    claim_text: str,
    *,
    started_at: float,
    time_budget_seconds: float,
    diagnostics: RetrievalDiagnostics | None = None,
) -> list[SourceRecord]:
    if enrich_fn is None:
        return records

    doi_by_record: list[str | None] = [
        normalize_api_doi(record.doi) for record in records
    ]
    missing_records = [
        (record, doi)
        for record, doi in zip(records, doi_by_record, strict=True)
        if not (record.abstract and record.abstract.strip()) and doi is not None
    ]
    title_scores = lexical_overlap_scores(
        claim_text,
        [record.title for record, _doi in missing_records],
    )
    remaining = time_budget_seconds - (time.monotonic() - started_at)
    minimum_remaining = min(
        _ENRICHMENT_MINIMUM_REMAINING_SECONDS,
        max(2.0, time_budget_seconds / 2),
    )
    if not missing_records or remaining < minimum_remaining:
        return records

    seen_dois: set[str] = set()
    ranked_missing_dois: list[str] = []
    for (_record, doi), _score in sorted(
        zip(missing_records, title_scores, strict=True),
        key=lambda item: -item[1],
    ):
        if doi is not None and doi.casefold() not in seen_dois:
            ranked_missing_dois.append(doi)
            seen_dois.add(doi.casefold())
        if len(ranked_missing_dois) == 40:
            break
    missing_dois = ranked_missing_dois

    executor = ThreadPoolExecutor(
        max_workers=1, thread_name_prefix="verifai-doi-enrichment"
    )
    deadline_monotonic = started_at + time_budget_seconds

    def run_enrichment() -> list[SourceRecord]:
        set_request_deadline(deadline_monotonic)
        try:
            return enrich_fn(missing_dois)
        finally:
            request_diagnostics = take_request_diagnostics()
            clear_request_deadline()
            if diagnostics is not None:
                with diagnostics._lock:
                    diagnostics.source_request_diagnostics.extend(
                        {
                            "source": "openalex",
                            "variant": "doi_enrichment",
                            "seconds": item.seconds,
                            "attempts": item.attempts,
                            "status_codes": list(item.status_codes),
                            "backoff_seconds": item.backoff_seconds,
                            "safe_error_detail": item.safe_error_detail,
                            "started_monotonic": item.started_monotonic,
                            "finished_monotonic": item.finished_monotonic,
                        }
                        for item in request_diagnostics
                    )

    future = executor.submit(run_enrichment)
    try:
        enriched_records = future.result(timeout=remaining)
        if not isinstance(enriched_records, list) or any(
            not isinstance(record, SourceRecord) for record in enriched_records
        ):
            raise ValueError("OpenAlex returned invalid enrichment records")
    except FutureTimeoutError:
        logger.warning(
            "OpenAlex DOI enrichment timed out; continuing without enrichment"
        )
        future.cancel()
        return records
    except Exception as error:
        logger.warning(
            "OpenAlex DOI enrichment failed; continuing without enrichment (%s)",
            type(error).__name__,
        )
        return records
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    enriched_by_doi = {
        doi.casefold(): record
        for record in enriched_records
        if (doi := normalize_api_doi(record.doi)) is not None
    }
    return [
        _fill_missing_metadata(record, enriched_by_doi[doi.casefold()])
        if doi is not None
        and doi.casefold() in enriched_by_doi
        and not (record.abstract and record.abstract.strip())
        else record
        for record, doi in zip(records, doi_by_record, strict=True)
    ]


def _safe_failure_code(error: Exception) -> str:
    if isinstance(error, SourceUnavailableError):
        if error.reason == "openalex_budget":
            return "openalex_budget"
        if error.status_code is not None:
            return f"http_{error.status_code}"
        return "source_unavailable"
    if isinstance(error, (TimeoutError,)):
        return "timeout"
    if isinstance(error, (TypeError, ValueError, AttributeError)):
        return "invalid_response"
    return "source_error"


def _first_author_surname(authors: str) -> str | None:
    first_author = re.split(r"\s+(?:&|and)\s+", authors, maxsplit=1)[0]
    first_author = re.sub(r"\s+et\s+al\.?$", "", first_author, flags=re.IGNORECASE)
    tokens = first_author.strip().split()
    return tokens[-1].casefold() if tokens else None


def _record_surname(record: SourceRecord) -> str | None:
    if not record.authors:
        return None
    first_author = record.authors[0].strip()
    if not first_author:
        return None
    if "," in first_author:
        surname = first_author.split(",", 1)[0].strip()
    else:
        surname = first_author.split()[-1]
    return surname.casefold() or None


def _matches_cited_hint(record: SourceRecord, queries: QuerySet) -> bool:
    surname = _record_surname(record)
    if surname is None or record.year is None:
        return False
    return any(
        hint.get("year") == record.year
        and _first_author_surname(hint.get("authors", "")) == surname
        for hint in queries.citation_hints
        if hint.get("year") is not None
    )


def _valid_source_record(record: SourceRecord, api_name: str) -> bool:
    if (
        record.source_api != api_name
        or not isinstance(record.external_id, str)
        or not isinstance(record.title, str)
        or not isinstance(record.authors, list)
        or any(not isinstance(author, str) for author in record.authors)
    ):
        return False
    optional_strings = (
        record.institution,
        record.venue,
        record.doi,
        record.url,
        record.abstract,
        record.work_type,
    )
    return (
        all(value is None or isinstance(value, str) for value in optional_strings)
        and (record.year is None or type(record.year) is int)
        and (
            record.cited_by_count is None
            or type(record.cited_by_count) is int
        )
        and (record.is_retracted is None or type(record.is_retracted) is bool)
        and isinstance(record.also_found_in, list)
    )


def _retrieve_source(
    search_fn: SearchFunction,
    api_name: str,
    variant: str,
    query: str,
    limit: int,
    deadline_monotonic: float,
    diagnostics: RetrievalDiagnostics | None,
) -> list[SourceRecord]:
    set_request_deadline(deadline_monotonic)
    try:
        try:
            records = search_fn(query, limit)
        except Exception:
            raise
        finally:
            request_diagnostics = take_request_diagnostics()
            if diagnostics is not None:
                with diagnostics._lock:
                    diagnostics.source_request_diagnostics.extend(
                        {
                            "source": api_name,
                            "variant": variant,
                            "seconds": item.seconds,
                            "attempts": item.attempts,
                            "status_codes": list(item.status_codes),
                            "backoff_seconds": item.backoff_seconds,
                            "safe_error_detail": item.safe_error_detail,
                            "started_monotonic": item.started_monotonic,
                            "finished_monotonic": item.finished_monotonic,
                        }
                        for item in request_diagnostics
                    )
    finally:
        clear_request_deadline()
    if not isinstance(records, list) or any(
        not isinstance(record, SourceRecord)
        or not _valid_source_record(record, api_name)
        for record in records
    ):
        raise ValueError("Source returned invalid records")
    return records


def _different_passage_parts(first: Passage, second: Passage) -> bool:
    if first.title_only or second.title_only:
        return False
    first_end = first.sentence_start + first.sentence_count
    second_end = second.sentence_start + second.sentence_count
    return first_end <= second.sentence_start or second_end <= first.sentence_start


def _group_passages_by_work(
    ranked_passages: list[RankedPassage],
    record_by_reference: dict[tuple[str, str], SourceRecord],
) -> list[tuple[SourceRecord, list[RankedPassage]]]:
    groups: dict[
        tuple[str, str, int | str], tuple[SourceRecord, list[RankedPassage]]
    ] = {}
    for candidate in ranked_passages:
        reference = candidate.passage.source_ref
        record = record_by_reference.get(
            (reference.source_api, reference.external_id)
        )
        if record is None:
            continue
        key = work_identity(record)
        group = groups.get(key)
        if group is None:
            groups[key] = (record, [candidate])
            continue

        passages = group[1]
        best = passages[0]
        if (
            len(passages) == 1
            and candidate.relevance >= best.relevance * 0.9
            and _different_passage_parts(best.passage, candidate.passage)
        ):
            passages.append(candidate)

    return list(groups.values())


def retrieve_for_claim(
    claim_text: str,
    subject: str | None,
    *,
    search_fns: dict[str, SearchFunction],
    embed_fn: EmbedFunction,
    enrich_fn: EnrichmentFunction | None = None,
    top_k: int = 5,
    per_source_limit: int = 10,
    time_budget_seconds: float = 20.0,
    diagnostics: RetrievalDiagnostics | None = None,
    semantic_scholar_circuit: SemanticScholarSessionCircuit | None = None,
) -> RetrievalResult:
    """Fetch one claim's evidence with bounded parallel source searches."""
    if (
        isinstance(time_budget_seconds, bool)
        or not isinstance(time_budget_seconds, (int, float))
        or not math.isfinite(time_budget_seconds)
    ):
        raise ValueError("time_budget_seconds must be finite")
    if type(top_k) is not int or top_k < 0:
        raise ValueError("top_k must be a non-negative integer")

    started_at = time.monotonic()
    total_started_at = time.perf_counter()
    query_started_at = time.perf_counter()
    queries = build_queries(claim_text)
    if diagnostics is not None:
        diagnostics.query_building_seconds = (
            time.perf_counter() - query_started_at
        )
    selected = _selected_queries(queries, claim_text, subject)
    if diagnostics is not None:
        for api_name, variant, query in selected:
            observation_name = (
                "openalex_semantic"
                if api_name == "openalex" and variant == "semantic"
                else api_name
            )
            diagnostics.query_variants[(observation_name, query)] = variant
    futures: dict[Future[list[SourceRecord]], tuple[str, str]] = {}
    source_queries: list[tuple[str, str, str]] = []
    sources_failed: dict[str, str] = {}
    query_failures: dict[str, list[str]] = {}
    successful_queries: set[str] = set()
    openalex_semantic_records: list[SourceRecord] = []
    for api_name, variant, query in selected:
        if (
            api_name == "openalex"
            and variant == "semantic"
            and "openalex_semantic" not in search_fns
        ):
            continue
        search_fn = (
            search_fns.get("openalex_semantic")
            if api_name == "openalex" and variant == "semantic"
            else search_fns.get(api_name)
        )
        if search_fn is None:
            sources_failed[api_name] = "not_configured"
            continue
        source_queries.append((api_name, variant, query))

    sources_queried = list(
        dict.fromkeys(api_name for api_name, _, _ in source_queries)
    )
    if time_budget_seconds <= 0 or not sources_queried:
        if diagnostics is not None:
            diagnostics.total_seconds = time.perf_counter() - total_started_at
        return RetrievalResult(
            evidence=[],
            sources_queried=[],
            sources_failed=sources_failed,
            unavailable=True,
        )

    openalex_budget_blocked = Event()

    def guard_openalex(search_fn: SearchFunction) -> SearchFunction:
        def guarded(query: str, limit: int) -> list[SourceRecord]:
            if openalex_budget_blocked.is_set():
                raise SourceUnavailableError("openalex", "openalex_budget")
            try:
                return search_fn(query, limit)
            except SourceUnavailableError as error:
                if error.reason == "openalex_budget":
                    openalex_budget_blocked.set()
                raise

        return guarded

    guarded_source_queries: list[
        tuple[str, str, str, SearchFunction]
    ] = []
    for api_name, variant, query in source_queries:
        selected_fn = (
            search_fns["openalex_semantic"]
            if api_name == "openalex" and variant == "semantic"
            else search_fns[api_name]
        )
        if api_name == "openalex":
            selected_fn = guard_openalex(selected_fn)
        if (
            api_name == "semantic_scholar"
            and semantic_scholar_circuit is not None
        ):
            def guard_semantic(
                search_fn: SearchFunction,
                circuit: SemanticScholarSessionCircuit =
                    semantic_scholar_circuit,
            ) -> SearchFunction:
                def guarded(query: str, limit: int) -> list[SourceRecord]:
                    if circuit.should_skip():
                        raise SourceUnavailableError(
                            "semantic_scholar",
                            "circuit_open",
                        )
                    started = time.perf_counter()
                    try:
                        return search_fn(query, limit)
                    except SourceUnavailableError as error:
                        circuit.record_failure(error)
                        if diagnostics is not None:
                            diagnostics.semantic_scholar_status_code = (
                                error.status_code
                            )
                        raise
                    finally:
                        if diagnostics is not None:
                            diagnostics.semantic_scholar_seconds += (
                                time.perf_counter() - started
                            )

                return guarded

            selected_fn = guard_semantic(selected_fn)
        guarded_source_queries.append(
            (api_name, variant, query, selected_fn)
        )

    executor = ThreadPoolExecutor(
        max_workers=4, thread_name_prefix="verifai-source-search"
    )
    source_search_started_at = time.perf_counter()
    limiter_wait_at_start = source_request_limiter.wait_seconds
    try:
        from .sources.semantic_scholar import _REQUEST_THROTTLE
        throttle_wait_at_start = _REQUEST_THROTTLE.wait_seconds
    except Exception:
        throttle_wait_at_start = 0.0
    try:
        for api_name, variant, query, selected_fn in guarded_source_queries:
            deadline_monotonic = (
                started_at + time_budget_seconds
            )
            futures[
                executor.submit(
                    _retrieve_source,
                    selected_fn,
                    api_name,
                    variant,
                    query,
                    per_source_limit,
                    deadline_monotonic,
                    diagnostics,
                )
            ] = (api_name, variant)
        if diagnostics is not None:
            diagnostics.queries_started = len(futures)

        remaining = max(0.0, time_budget_seconds - (time.monotonic() - started_at))
        _, pending = wait(futures, timeout=remaining)
        if diagnostics is not None:
            diagnostics.queries_finished = len(futures) - len(pending)
            diagnostics.queries_cut_off = len(pending)
            diagnostics.rate_limiter_wait_seconds = (
                source_request_limiter.wait_seconds - limiter_wait_at_start
            )
            try:
                from .sources.semantic_scholar import _REQUEST_THROTTLE
                diagnostics.semantic_throttle_wait_seconds = (
                    _REQUEST_THROTTLE.wait_seconds - throttle_wait_at_start
                )
            except Exception:
                diagnostics.semantic_throttle_wait_seconds = 0.0
        records: list[SourceRecord] = []
        for future, (api_name, variant) in futures.items():
            if future in pending:
                future.cancel()
                query_failures.setdefault(api_name, []).append("timeout")
                continue
            try:
                source_records = future.result()
            except Exception as error:
                query_failures.setdefault(api_name, []).append(
                    _safe_failure_code(error)
                )
                continue
            successful_queries.add(api_name)
            if api_name == "openalex" and variant == "semantic":
                openalex_semantic_records.extend(source_records)
            records.extend(source_records)

        for api_name, failures in query_failures.items():
            if api_name not in successful_queries:
                sources_failed[api_name] = failures[0]
        if diagnostics is not None:
            diagnostics.source_search_seconds = (
                time.perf_counter() - source_search_started_at
            )
        merged_records = merge_records(
            [record for record in records if not record.is_snippet]
        )
        snippet_records = [record for record in records if record.is_snippet]
        merged_records, snippet_records = _match_snippets_to_records(
            merged_records,
            snippet_records,
        )
        merged_records.extend(snippet_records)
        enrichment_started_at = time.perf_counter()
        guarded_enrich_fn = enrich_fn
        if enrich_fn is not None and openalex_budget_blocked.is_set():
            guarded_enrich_fn = None
        merged_records = _enrich_missing_abstracts(
            merged_records,
            guarded_enrich_fn,
            claim_text,
            started_at=started_at,
            time_budget_seconds=time_budget_seconds,
            diagnostics=diagnostics,
        )
        openalex_semantic_refs = {
            (record.source_api, record.external_id)
            for record in openalex_semantic_records
        }
        openalex_semantic_dois = {
            doi
            for record in openalex_semantic_records
            if (doi := normalize_api_doi(record.doi)) is not None
        }
        openalex_semantic_titles = {
            (normalized_title(record.title), record.year)
            for record in openalex_semantic_records
            if record.year is not None
        }
        openalex_semantic_work_ids = {
            work_identity(record)
            for record in merged_records
            if (
                (record.source_api, record.external_id) in openalex_semantic_refs
                or (
                    normalize_api_doi(record.doi) is not None
                    and normalize_api_doi(record.doi) in openalex_semantic_dois
                )
                or (
                    record.year is not None
                    and (normalized_title(record.title), record.year)
                    in openalex_semantic_titles
                )
            )
        }
        if diagnostics is not None:
            diagnostics.enrichment_seconds = (
                time.perf_counter() - enrichment_started_at
            )
            diagnostics.merged_records = list(merged_records)
            snippets = [record for record in snippet_records]
            diagnostics.semantic_scholar_snippet_works = len(
                {record.external_id for record in snippets}
            )
            diagnostics.semantic_scholar_snippet_doi_count = len(
                {
                    record.external_id
                    for record in snippets
                    if record.snippet_doi_resolved
                }
            )

        passages: list[Passage] = []
        record_by_reference: dict[tuple[str, str], SourceRecord] = {}
        passage_extraction_started_at = time.perf_counter()
        for record in merged_records:
            record_by_reference[(record.source_api, record.external_id)] = record
            passages.extend(extract_passages(record))
        if diagnostics is not None:
            diagnostics.passage_extraction_seconds = (
                time.perf_counter() - passage_extraction_started_at
            )
            diagnostics.passages = list(passages)
            diagnostics.passages_before_embedding = len(passages)
        passages_to_rank = prefilter_passages(
            claim_text,
            passages,
            record_by_reference,
            maximum=settings.retrieval_max_passages_to_embed,
            high_title_match=_HIGH_TITLE_MATCH_THRESHOLD,
            always_keep_works={
                *openalex_semantic_work_ids,
                *(
                    work_identity(record)
                    for record in snippet_records
                ),
            },
        )
        if diagnostics is not None:
            diagnostics.passages_after_embedding = len(passages_to_rank)
            diagnostics.passages_after_prefilter = list(passages_to_rank)
        ranking_diagnostics = [] if diagnostics is not None else None
        ranking_timings: dict[str, float] = {}
        ranked_passages: list[RankedPassage] = (
            rank_passages(
                claim_text,
                passages_to_rank,
                embed_fn=embed_fn,
                top_k=len(passages_to_rank),
                diagnostics=ranking_diagnostics,
                timings=ranking_timings,
            )
            if top_k > 0
            else []
        )
        if diagnostics is not None:
            diagnostics.passage_rankings = ranking_diagnostics or []
            diagnostics.embedding_seconds = ranking_timings.get(
                "embedding_seconds", 0.0
            )
            diagnostics.ranking_seconds = ranking_timings.get(
                "ranking_seconds", 0.0
            )

        work_groups = _group_passages_by_work(
            ranked_passages,
            record_by_reference,
        )
        if settings.retrieval_rank_fusion:
            relevance_rank = {
                work_identity(record): rank
                for rank, (record, _) in enumerate(work_groups, start=1)
            }
            query_returns: dict[str, dict[str, int]] = {}
            if diagnostics is not None:
                for observation in diagnostics.source_searches:
                    for returned_rank, record in enumerate(
                        observation.records, start=1
                    ):
                        identity = work_identity(record)
                        channels = query_returns.setdefault(identity, {})
                        channel = (
                            f"{observation.source_api}/{observation.query_variant}"
                        )
                        channels[channel] = min(
                            channels.get(channel, returned_rank),
                            returned_rank,
                        )
            agreement_data: dict[str, tuple[int, int]] = {}
            for identity, channels in query_returns.items():
                agreement_data[identity] = (
                    len(channels),
                    min(channels.values()),
                )
            agreement_rank = {
                identity: rank
                for rank, identity in enumerate(
                    sorted(
                        set(relevance_rank).union(agreement_data),
                        key=lambda identity: (
                            -(agreement_data.get(identity, (0, 10001))[0]),
                            agreement_data.get(identity, (0, 10001))[1],
                            relevance_rank.get(identity, 10001),
                        ),
                    ),
                    start=1,
                )
            }
            work_groups = sorted(
                work_groups,
                key=lambda item: -(
                    1.0 / (60 + relevance_rank[work_identity(item[0])])
                    + 1.0 / (
                        60
                        + agreement_rank[work_identity(item[0])]
                    )
                ),
            )
        if diagnostics is not None:
            diagnostics.work_rankings = [
                WorkRankObservation(
                    record=record,
                    rank=rank,
                    passage_count=len(work_passages),
                    best_relevance=work_passages[0].relevance,
                )
                for rank, (record, work_passages) in enumerate(
                    work_groups, start=1
                )
            ]

        evidence: list[RankedEvidence] = []
        for rank, (record, work_passages) in enumerate(
            work_groups[:top_k], start=1
        ):
            ranked_passage = work_passages[0]
            if record.credibility_unknown:
                credibility_score = None
                credibility_reason = (
                    "Credibility is unknown because Semantic Scholar metadata "
                    "could not be resolved."
                )
                credibility_flags = ["no_doi"]
            else:
                credibility = score_source(record)
                credibility_score = credibility.score
                credibility_reason = credibility.reason
                credibility_flags = credibility.flags
            flags = list(
                dict.fromkeys([*ranked_passage.flags, *credibility_flags])
            )
            evidence.append(
                RankedEvidence(
                    record=record,
                    passage=ranked_passage.passage,
                    relevance=ranked_passage.relevance,
                    embedding_score=ranked_passage.embedding_score,
                    lexical_score=ranked_passage.lexical_score,
                    credibility_score=credibility_score,
                    credibility_reason=credibility_reason,
                    flags=flags,
                    matches_cited_hint=_matches_cited_hint(record, queries),
                    rank=rank,
                    additional_passages=tuple(
                        candidate.passage for candidate in work_passages[1:]
                    ),
                )
            )

        if diagnostics is not None:
            diagnostics.total_seconds = time.perf_counter() - total_started_at
        return RetrievalResult(
            evidence=evidence,
            sources_queried=sources_queried,
            sources_failed=sources_failed,
            unavailable=(
                not sources_queried
                or all(api_name in sources_failed for api_name in sources_queried)
            ),
        )
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
