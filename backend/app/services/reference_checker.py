from __future__ import annotations

import difflib
import html
import re
import time
import unicodedata
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Iterable

from ..config import settings
from .sources.base import (
    SourceRecord,
    SourceUnavailableError,
    clear_request_deadline,
    set_request_deadline,
)
from .sources.cache import cached_search
from .sources import crossref, openalex

_NOT_LOCATED_NOTE = (
    "No matching publication was found. This does not prove the reference is fabricated."
)


@dataclass
class ReferenceCheck:
    match_status: str
    matched_record: dict | None
    field_checks: list[dict]
    flags: list[str]
    notes: str


def _normalize(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<[^>]{0,200}>", " ", text)
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(
        character
        for character in text
        if unicodedata.category(character) != "Mn"
    )
    text = text.replace("&", " and ")
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _title_variants(text: str | None) -> list[str]:
    if not text:
        return []
    unescaped = html.unescape(text)
    unescaped = re.sub(r"<[^>]{0,200}>", " ", unescaped)
    normalized = _normalize(unescaped)
    variants = [normalized]
    main_title = _normalize(unescaped.split(":", 1)[0])
    if main_title and main_title not in variants:
        variants.append(main_title)
    return variants


def _title_similarity(cited: str | None, found: str | None) -> float:
    if not cited or not found:
        return 0.0
    left_variants = _title_variants(cited)
    right_variants = _title_variants(found)
    if not left_variants or not right_variants:
        return 0.0
    similarities: list[float] = []
    for left in left_variants:
        for right in right_variants:
            left_tokens = set(left.split())
            right_tokens = set(right.split())
            dice = (
                2.0 * len(left_tokens & right_tokens)
                / (len(left_tokens) + len(right_tokens))
                if left_tokens or right_tokens
                else 0.0
            )
            sequence = difflib.SequenceMatcher(
                None, left, right, autojunk=False
            ).ratio()
            similarities.append(max(dice, sequence))
    return max(similarities)


def _surname(value: str) -> str:
    value = html.unescape(value)
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(
        character
        for character in value
        if unicodedata.category(character) != "Mn"
    )
    value = re.sub(r"(?i)\bet\s+al\.?", " ", value)
    value = re.sub(r"\b(?:jr|sr|ii|iii|iv)\b", " ", value)
    if "," in value:
        value = value.split(",", 1)[0]
    tokens = re.findall(r"[^\W\d_]+", value, flags=re.UNICODE)
    if not tokens:
        return ""
    while len(tokens) > 1 and len(tokens[-1]) == 1:
        tokens.pop()
    return tokens[-1]


def _author_overlap(cited: Iterable[str], found: Iterable[str]) -> float:
    cited_surnames = [_surname(value) for value in cited]
    found_surnames = [_surname(value) for value in found]
    cited_surnames = [surname for surname in cited_surnames if surname]
    found_surnames = [surname for surname in found_surnames if surname]
    if not cited_surnames or not found_surnames:
        return 0.0
    return float(cited_surnames[0] == found_surnames[0])


def _field_check(
    field: str,
    cited: object,
    found: object,
    result: str,
    similarity: float | None = None,
    threshold: float | None = None,
) -> dict:
    return {
        "field": field,
        "cited_value": cited,
        "found_value": found,
        "result": result,
        "similarity": similarity,
        "threshold": threshold,
    }


def _record_dict(record: SourceRecord) -> dict:
    return {
        "source_api": record.source_api,
        "external_id": record.external_id,
        "title": record.title,
        "authors": list(record.authors),
        "venue": record.venue,
        "year": record.year,
        "doi": record.doi,
        "url": record.url,
        "is_retracted": record.is_retracted,
    }


def _venue_similarity(cited: str | None, found: str | None) -> float:
    if not cited or not found:
        return 0.0
    left = _normalize(cited)
    right = _normalize(found)
    if left == right:
        return 1.0
    abbreviations = {
        "j": "journal",
        "jrnl": "journal",
        "proc": "proceedings",
        "conf": "conference",
        "int": "international",
        "rev": "review",
        "trans": "transactions",
    }
    ignored = {"a", "an", "and", "of", "the", "in"}
    left_tokens = {
        abbreviations.get(token, token)
        for token in left.split()
        if token not in ignored
    }
    right_tokens = {
        abbreviations.get(token, token)
        for token in right.split()
        if token not in ignored
    }
    overlap = (
        2 * len(left_tokens & right_tokens) / (len(left_tokens) + len(right_tokens))
        if left_tokens or right_tokens
        else 0.0
    )
    sequence = difflib.SequenceMatcher(None, left, right, autojunk=False).ratio()
    return max(overlap, sequence)


def _candidate_score(
    candidate: SourceRecord,
    cited_title: str | None,
    cited_authors: list[str],
    cited_year: int | None,
) -> tuple[float, int]:
    title_similarity = _title_similarity(cited_title, candidate.title)
    author_similarity = _author_overlap(cited_authors, candidate.authors)
    year_score = (
        1.0
        if cited_year is not None and candidate.year == cited_year
        else 0.5
        if cited_year is not None
        and candidate.year is not None
        and abs(candidate.year - cited_year) == 1
        else 0.0
    )
    score = (
        0.55 * title_similarity
        + 0.30 * author_similarity
        + 0.15 * year_score
    )
    completeness = sum(
        value is not None and value != ""
        for value in (
            candidate.doi,
            candidate.year,
            candidate.venue,
            candidate.authors[0] if candidate.authors else None,
        )
    )
    return score, completeness


def _dedupe_candidates(
    candidates: list[SourceRecord],
    cited_title: str | None,
    cited_authors: list[str],
    cited_year: int | None,
) -> list[SourceRecord]:
    best_by_work: dict[str, SourceRecord] = {}
    for candidate in candidates:
        key = (
            f"doi:{candidate.doi.casefold()}"
            if candidate.doi
            else f"title:{_normalize(candidate.title)}:{candidate.year or ''}"
        )
        current = best_by_work.get(key)
        if current is None or _candidate_score(
            candidate, cited_title, cited_authors, cited_year
        ) > _candidate_score(current, cited_title, cited_authors, cited_year):
            best_by_work[key] = candidate
    return list(best_by_work.values())


def classify_reference(
    cited_title: str | None,
    cited_authors: list[str],
    cited_year: int | None,
    cited_venue: str | None,
    cited_doi: str | None,
    candidates: list[SourceRecord],
) -> ReferenceCheck:
    if not cited_title and cited_doi is None:
        return ReferenceCheck(
            "not_located",
            None,
            [],
            ["too_little_detail"],
            _NOT_LOCATED_NOTE,
        )
    if not candidates:
        return ReferenceCheck(
            "not_located",
            None,
            [],
            [],
            _NOT_LOCATED_NOTE,
        )

    candidates = _dedupe_candidates(
        candidates, cited_title, cited_authors, cited_year
    )
    best = max(
        candidates,
        key=lambda candidate: _candidate_score(
            candidate, cited_title, cited_authors, cited_year
        ),
    )
    best_score, _ = _candidate_score(
        best, cited_title, cited_authors, cited_year
    )

    record = _record_dict(best)
    title_similarity = _title_similarity(cited_title, best.title)
    author_similarity = _author_overlap(cited_authors, best.authors)
    year_result = "unknown"
    year_note = None
    if cited_year is None or best.year is None:
        year_result = "unknown"
    elif cited_year == best.year:
        year_result = "match"
    elif abs(cited_year - best.year) == 1:
        year_result = "partial"
        year_note = "Publication year differs by one"
    else:
        year_result = "different"

    title_result = (
        "match"
        if title_similarity >= settings.reference_title_match_threshold
        else "different"
        if title_similarity < settings.reference_partial_threshold
        else "partial"
    )
    author_result = (
        "match"
        if author_similarity >= settings.reference_author_match_threshold
        else "different"
        if author_similarity < settings.reference_partial_threshold
        else "partial"
    )
    doi_result = "unknown"
    if cited_doi:
        doi_result = (
            "match"
            if best.doi and best.doi.casefold() == cited_doi.casefold()
            else "different"
        )

    venue_similarity = _venue_similarity(cited_venue, best.venue)
    venue_result = (
        "match"
        if venue_similarity >= settings.reference_venue_match_threshold
        else "partial" if venue_similarity >= settings.reference_partial_threshold
        else "different" if cited_venue and best.venue
        else "unknown"
    )

    year_similarity = (
        1.0
        if year_result == "match"
        else 0.5
        if year_result == "partial"
        else 0.0
        if year_result == "different"
        else None
    )
    field_checks = [
        _field_check(
            "title",
            cited_title,
            best.title,
            title_result,
            title_similarity,
            settings.reference_title_match_threshold,
        ),
        _field_check(
            "authors",
            cited_authors,
            best.authors,
            author_result,
            author_similarity,
            settings.reference_author_match_threshold,
        ),
        _field_check("year", cited_year, best.year, year_result, year_similarity, 1.0),
        _field_check(
            "venue",
            cited_venue,
            best.venue,
            venue_result,
            venue_similarity if cited_venue and best.venue else None,
            settings.reference_venue_match_threshold,
        ),
        _field_check(
            "doi",
            cited_doi,
            best.doi,
            doi_result,
            1.0 if doi_result == "match" else 0.0 if doi_result == "different" else None,
            1.0,
        ),
    ]
    flags: list[str] = []
    if best.is_retracted is True:
        flags.append("retracted")

    if cited_doi and best.doi and best.doi.casefold() == cited_doi.casefold():
        doi_points_elsewhere = title_similarity < 0.5
    else:
        doi_points_elsewhere = False
    if cited_doi and best.doi and doi_points_elsewhere:
        flags.append("doi_points_to_different_work")
        return ReferenceCheck(
            "not_located",
            record,
            field_checks,
            flags,
            "The DOI resolves, but it points to a different work. "
            "This does not prove the reference is fabricated.",
        )

    differences = [
        check["field"] for check in field_checks
        if check["result"] in {"different", "partial"}
    ]
    if best_score < settings.reference_partial_threshold:
        return ReferenceCheck(
            "not_located",
            record,
            field_checks,
            flags,
            _NOT_LOCATED_NOTE,
        )
    matched = (
        title_result == "match"
        and author_result == "match"
        and (year_result == "match" or year_result == "unknown")
        and (not cited_doi or doi_result in {"match", "unknown"})
    )
    if matched:
        note = "The citation matches the found publication."
        if year_note:
            note += f" {year_note}."
        return ReferenceCheck("matched", record, field_checks, flags, note)
    if differences:
        note = "Similar publication found; differing fields: " + ", ".join(differences) + "."
        if year_note:
            note += f" {year_note}."
        if cited_doi and doi_result == "different":
            note += " This does not prove the reference is fabricated."
        return ReferenceCheck("partial", record, field_checks, flags, note)
    return ReferenceCheck("not_located", record, field_checks, flags, _NOT_LOCATED_NOTE)


def _doi_lookup(
    doi: str,
    source_circuit: dict[str, bool],
) -> list[SourceRecord]:
    records: list[SourceRecord] = []
    if not source_circuit.get("crossref"):
        try:
            record = crossref.get_by_doi(doi)
            if record:
                records.append(record)
        except (SourceUnavailableError, TimeoutError, RuntimeError):
            source_circuit["crossref"] = True
    if not records and not source_circuit.get("openalex"):
        try:
            record = openalex.get_by_doi(doi)
            if record:
                records.append(record)
        except (SourceUnavailableError, TimeoutError, RuntimeError):
            source_circuit["openalex"] = True
    return records


def _bibliographic_search(
    title: str | None,
    authors: list[str],
    year: int | None,
    source_circuit: dict[str, bool],
) -> list[SourceRecord]:
    if not title:
        return []
    first_author = authors[0] if authors else ""
    query =     " ".join(
        part
        for part in (
            title,
            first_author,
            str(year) if year is not None else "",
        )
        if part
    )
    records: list[SourceRecord] = []
    if not source_circuit.get("crossref"):
        try:
            found = cached_search(crossref.search, "crossref", query, 5)
            records.extend(found)
        except (SourceUnavailableError, TimeoutError, RuntimeError):
            source_circuit["crossref"] = True
    if not source_circuit.get("openalex"):
        try:
            found = cached_search(openalex.search, "openalex", query, 5)
            records.extend(found)
        except (SourceUnavailableError, TimeoutError, RuntimeError):
            source_circuit["openalex"] = True
    return records[:10]


def check_one_reference(
    title: str | None,
    authors: list[str],
    venue: str | None,
    year: int | None,
    doi: str | None,
    *,
    source_circuit: dict[str, bool] | None = None,
) -> ReferenceCheck:
    if not title and doi is None:
        return classify_reference(title, authors, year, venue, doi, [])
    circuit = source_circuit if source_circuit is not None else {}
    deadline = time.monotonic() + 10.0
    set_request_deadline(deadline)
    try:
        candidates = _doi_lookup(doi, circuit) if doi else []
        if not candidates:
            candidates = _bibliographic_search(title, authors, year, circuit)
        return classify_reference(title, authors, year, venue, doi, candidates)
    finally:
        clear_request_deadline()


def check_references_bounded(
    parsed_references: list[dict],
) -> list[ReferenceCheck]:
    circuit: dict[str, bool] = {}
    checks: list[ReferenceCheck] = [None] * len(parsed_references)  # type: ignore[list-item]
    pool_size = min(3, len(parsed_references))
    if pool_size == 0:
        return []

    def run(index: int, item: dict) -> tuple[int, ReferenceCheck]:
        try:
            result = check_one_reference(
                item["title"],
                item["authors"],
                item["venue"],
                item["year"],
                item["doi"],
                source_circuit=circuit,
            )
        except Exception:
            result = ReferenceCheck(
                "not_located",
                None,
                [],
                [],
                _NOT_LOCATED_NOTE,
            )
        return index, result

    with ThreadPoolExecutor(
        max_workers=pool_size,
        thread_name_prefix="verifai-reference-check",
    ) as executor:
        futures: dict[Future, int] = {}
        next_index = 0
        while futures or next_index < len(parsed_references):
            while next_index < len(parsed_references) and len(futures) < pool_size:
                futures[
                    executor.submit(run, next_index, parsed_references[next_index])
                ] = next_index
                next_index += 1
            if not futures:
                break
            completed, _ = wait(futures, return_when="FIRST_COMPLETED")
            for future in completed:
                futures.pop(future, None)
                index, result = future.result()
                checks[index] = result
    return checks
