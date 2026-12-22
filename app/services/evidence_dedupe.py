from __future__ import annotations

import re
import unicodedata
from dataclasses import replace

from .sources.base import SourceApi, SourceRecord, normalize_api_doi


def normalized_title(title: str) -> str:
    without_punctuation = "".join(
        " " if unicodedata.category(character).startswith("P") else character
        for character in title.casefold()
    )
    return re.sub(r"\s+", " ", without_punctuation).strip()


def _work_key(record: SourceRecord) -> tuple[str, str, int | str] | None:
    if record.title_match_identity:
        title = normalized_title(record.title)
        return ("title-match", title, "") if title else None
    doi = normalize_api_doi(record.doi)
    if doi:
        return ("doi", doi.casefold(), "")
    title = normalized_title(record.title)
    if title and record.year is not None:
        return ("title-year", title, record.year)
    return None


def work_identity(record: SourceRecord) -> tuple[str, str, int | str]:
    """Return a stable work key, with a record-specific fallback for incomplete metadata."""
    key = _work_key(record)
    if key is not None:
        return key
    return ("record", f"{record.source_api}:{record.external_id}", "")


def _has_text(value: str | None) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _primary_record(records: list[SourceRecord]) -> SourceRecord:
    return max(
        enumerate(records),
        key=lambda item: (
            _has_text(item[1].abstract),
            item[1].cited_by_count
            if isinstance(item[1].cited_by_count, int)
            else -1,
            -item[0],
        ),
    )[1]


def _first_value(
    records: list[SourceRecord],
    primary: SourceRecord,
    attribute: str,
    *,
    validated_doi: bool = False,
) -> str | None:
    values = [getattr(primary, attribute)]
    values.extend(
        getattr(record, attribute)
        for record in records
        if record is not primary
    )
    for value in values:
        if validated_doi:
            doi = normalize_api_doi(value)
            if doi:
                return doi
        elif _has_text(value):
            return value
    return None


def _sources_found(
    records: list[SourceRecord], primary: SourceRecord
) -> list[SourceApi]:
    sources: list[SourceApi] = []
    seen: set[SourceApi] = set()
    for record in records:
        for source_api in [record.source_api, *record.also_found_in]:
            if source_api != primary.source_api and source_api not in seen:
                seen.add(source_api)
                sources.append(source_api)
    return sources


def _merge_group(records: list[SourceRecord]) -> SourceRecord:
    primary = _primary_record(records)
    return replace(
        primary,
        authors=list(primary.authors),
        abstract=_first_value(records, primary, "abstract"),
        venue=_first_value(records, primary, "venue"),
        doi=_first_value(records, primary, "doi", validated_doi=True),
        url=_first_value(records, primary, "url"),
        is_retracted=(
            True
            if any(record.is_retracted is True for record in records)
            else primary.is_retracted
        ),
        also_found_in=_sources_found(records, primary),
    )


def merge_records(records: list[SourceRecord]) -> list[SourceRecord]:
    """Merge matching works without mutating source records or changing first-seen order."""
    groups: list[list[SourceRecord]] = []
    group_by_key: dict[tuple[str, str, int | str], int] = {}
    for record in records:
        key = _work_key(record)
        if key is None:
            groups.append([record])
            continue
        group_index = group_by_key.get(key)
        if group_index is None:
            group_by_key[key] = len(groups)
            groups.append([record])
        else:
            groups[group_index].append(record)
    return [_merge_group(group) for group in groups]
