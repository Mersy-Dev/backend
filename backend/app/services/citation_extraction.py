from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from ..services.sources.base import normalize_api_doi

MAX_REFERENCES = 30
MAX_REFERENCE_CHARS = 600

_HEADING_RE = re.compile(
    r"(?im)^\s{0,20}(?:references|bibliography|works\s+cited|reference\s+list|sources)\s*:?\s*$"
)
_NUMBERED_LINE_RE = re.compile(r"(?m)^[ \t]{0,20}(?:\[\d{1,4}\]|\d{1,4}[.)])[ \t]{1,20}")
_YEAR_RE = re.compile(r"(?<!\d)(18\d{2}|19\d{2}|20\d{2}|21\d{2})(?!\d)")
_DOI_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?"
    r"(10\.\d{4,9}/[-._;()/:A-Z0-9]{1,240})(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_PAREN_AUTHOR_YEAR_RE = re.compile(
    r"\(([^()\r\n]{1,160}?(?:et\s+al\.?|&|and)\s*[^\r\n()]{0,120}?"
    r"|[^()\r\n]{1,160}?)\s*,\s*(n\.?\s*d\.?|(?:18|19|20|21)\d{2})"
    r"(?:\s*;\s*[^()\r\n]{1,160}\s*,\s*(?:n\.?\s*d\.?|(?:18|19|20|21)\d{2}))?\)"
)
_PAREN_MULTI_RE = re.compile(
    r"\(([^()\r\n]{1,160})\s*,\s*"
    r"(n\.?\s*d\.?|(?:18|19|20|21)\d{2})"
    r"(?:\s*;\s*([^()\r\n]{1,160})\s*,\s*(n\.?\s*d\.?|(?:18|19|20|21)\d{2}))*\)"
)
_AUTHOR_YEAR_RE = re.compile(
    r"\b([A-Z][A-Za-z'’-]{1,30}(?:\s+(?:&|and)\s+[A-Z][A-Za-z'’-]{1,30}|(?:\s+et\s+al\.?))?)"
    r"\s*\(\s*((?:18|19|20|21)\d{2}|n\.?\s*d\.)\s*\)"
)
_NUMBERED_MARKER_RE = re.compile(r"\[(\d{1,4}(?:\s*[,;]\s*\d{1,4}){0,20})\]")
_LIST_NUMBER_RE = re.compile(r"^\s*(?:\[\d{1,4}\]|\d{1,4}[.)])\s+")


@dataclass(frozen=True)
class InTextCitation:
    raw_marker: str
    authors: list[str]
    year: int | None


@dataclass(frozen=True)
class ParsedCitation:
    authors: list[str]
    title: str | None
    venue: str | None
    year: int | None
    doi: str | None
    parse_quality: str


@dataclass(frozen=True)
class ExtractedReference:
    raw_text: str
    parsed: ParsedCitation
    in_text_markers: list[str]
    extra_count: int = 0


def strip_control_characters(text: str) -> str:
    if not isinstance(text, str):
        return ""
    decoded = text.encode("utf-8", errors="replace").decode("utf-8")
    return "".join(
        " " if unicodedata.category(character) == "Cc"
        and character not in "\r\n\t"
        else character
        for character in decoded
    )


def _clean(raw: str) -> str:
    return re.sub(r"\s+", " ", strip_control_characters(raw)).strip()


def _doi_from_match(match_text: str) -> str | None:
    text = re.sub(r"(?i)^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", match_text.strip())
    text = text.rstrip(".,;]")
    doi = normalize_api_doi(text)
    return doi.casefold() if doi else None


def _surname_tokens(value: str) -> list[str]:
    value = re.sub(r"(?i)\bet\s+al\.?", "", value)
    parts = re.split(r"\s*(?:&|and|;)\s*", value)
    surnames: list[str] = []
    for part in parts:
        initials_author_names = re.findall(
            r"([^\W\d_][^\W\d_'’-]*(?:\s+[^\W\d_][^\W\d_'’-]*){0,3})"
            r",\s*(?:[A-Z]\.\s*)+",
            part,
            flags=re.UNICODE,
        )
        if initials_author_names:
            for author_name in initials_author_names:
                surname = re.findall(
                    r"[^\W\d_][^\W\d_'’-]{1,39}",
                    author_name,
                    flags=re.UNICODE,
                )[-1].casefold()
                if surname not in surnames:
                    surnames.append(surname)
            continue
        words = re.findall(r"[^\W\d_][^\W\d_'’-]{1,39}", part, re.UNICODE)
        if words:
            surname = words[-1].casefold()
            if surname not in surnames:
                surnames.append(surname)
    return surnames


def extract_in_text_citations(text: str) -> list[InTextCitation]:
    cleaned = strip_control_characters(text)
    found: list[InTextCitation] = []
    seen: set[str] = set()
    for match in _AUTHOR_YEAR_RE.finditer(cleaned):
        raw = match.group(0)
        if raw not in seen:
            seen.add(raw)
            year_text = match.group(2)
            found.append(
                InTextCitation(
                    raw_marker=_clean(raw),
                    authors=_surname_tokens(match.group(1)),
                    year=None if year_text.lower().startswith("n") else int(year_text),
                )
            )
    for match in _PAREN_MULTI_RE.finditer(cleaned):
        raw = match.group(0)
        if raw not in seen:
            seen.add(raw)
            authors: list[str] = []
            years: list[int | None] = []
            chunks = re.findall(
                r"([^();]{1,160})\s*,\s*(n\.?\s*d\.?|(?:18|19|20|21)\d{2})",
                raw,
            )
            for author, year_text in chunks:
                authors.extend(_surname_tokens(author))
                years.append(
                    None if year_text.lower().startswith("n") else int(year_text)
                )
            found.append(
                InTextCitation(
                    raw_marker=_clean(raw),
                    authors=sorted(set(authors)),
                    year=years[-1] if len(years) == 1 else None,
                )
            )
    for match in _NUMBERED_MARKER_RE.finditer(cleaned):
        raw = match.group(0)
        if raw not in seen:
            seen.add(raw)
            found.append(InTextCitation(raw_marker=raw, authors=[], year=None))
    return found


def extract_claim_citations(text: str) -> list[dict]:
    return [
        {
            "raw_marker": citation.raw_marker,
            "authors": citation.authors,
            "year": citation.year,
        }
        for citation in extract_in_text_citations(text)
    ]


def _split_reference_segment(segment: str) -> list[str]:
    segment = strip_control_characters(segment)
    starts = list(
        re.finditer(
            r"(?m)^[ \t]{0,20}(?:\[\d{1,4}\]|\d{1,4}[.)])[ \t]{1,20}",
            segment,
        )
    )
    if starts:
        entries: list[str] = []
        for index, match in enumerate(starts):
            end = starts[index + 1].start() if index + 1 < len(starts) else len(segment)
            entry = _clean(segment[match.end():end])
            if entry:
                entries.append(entry)
        return entries
    lines = segment.splitlines()
    entries: list[str] = []
    current: list[str] = []
    for line in lines:
        if _LIST_NUMBER_RE.match(line):
            if current:
                entries.append(_clean(" ".join(current)))
                current = []
            current.append(_LIST_NUMBER_RE.sub("", line, count=1))
        elif not line.strip() and current:
            entries.append(_clean(" ".join(current)))
            current = []
        else:
            if line.strip():
                current.append(line.strip())
    if current:
        entries.append(_clean(" ".join(current)))
    return [entry for entry in entries if entry]


def _extract_reference_entries(text: str) -> list[str]:
    cleaned = strip_control_characters(text)
    numbered_starts = list(
        re.finditer(
            r"(?m)^[ \t]{0,20}(?:\[\d{1,4}\]|\d{1,4}[.)])[ \t]{1,20}",
            cleaned,
        )
    )
    if len(numbered_starts) > 1:
        entries: list[str] = []
        for index, match in enumerate(numbered_starts):
            end = (
                numbered_starts[index + 1].start()
                if index + 1 < len(numbered_starts)
                else len(cleaned)
            )
            entry = _clean(cleaned[match.end():end])
            if entry:
                entries.append(entry)
        if entries:
            return entries
    heading = _HEADING_RE.search(cleaned)
    entries: list[str] = []
    if heading:
        segment = cleaned[heading.end():]
        entries.extend(_split_reference_segment(segment))

    for match in _DOI_RE.finditer(cleaned):
        raw_doi = _doi_from_match(match.group(0))
        if raw_doi:
            candidate = _clean(match.group(0))
            if candidate not in entries:
                entries.append(candidate)
    return entries


def parse_citation(raw_text: str) -> ParsedCitation:
    raw = _clean(raw_text)
    doi_match = _DOI_RE.search(raw)
    doi = _doi_from_match(doi_match.group(0)) if doi_match else None
    year_match = _YEAR_RE.search(raw)
    year: int | None = None
    if year_match:
        candidate = int(year_match.group(0))
        if 1800 <= candidate <= datetime.now().year + 1:
            year = candidate
    if re.search(r"\bn\.?\s*d\.?\b", raw, re.IGNORECASE):
        year = None

    authors: list[str] = []
    before_year = raw[:year_match.start()] if year_match else raw[:200]
    author_text = before_year.strip().rstrip(" .,:;")
    if author_text:
        authors = _surname_tokens(author_text)
    if not authors:
        first = re.match(r"^\s*([A-Z][A-Za-z'’-]{1,40})", raw)
        if first:
            authors = [first.group(1).casefold()]

    title: str | None = None
    quoted = re.search(r"[“\"]([^“”\"]{1,500})[”\"]", raw)
    if quoted:
        title = _clean(quoted.group(1)).rstrip(".")
    elif year_match:
        after = re.sub(r"^[\s).:,-]+", "", raw[year_match.end():])
        if after:
            dot = re.match(r"^([^.\n]{1,500})(?:\.|$)", after)
            if dot:
                title = _clean(dot.group(1).strip())
                title = title.rstrip(".")

    venue: str | None = None
    citation_without_doi = raw[:doi_match.start()] if doi_match else raw
    after_title = citation_without_doi
    if title:
        title_index = citation_without_doi.lower().find(title.lower())
        if title_index >= 0:
            after_title = citation_without_doi[title_index + len(title):]
    venue_match = re.search(
        r"(?:\.\s*)?([A-Z][A-Za-z0-9& ,.-]{2,120})(?:,\s*\d{1,3}(?:\([\w-]+\))?)?",
        after_title,
    )
    if venue_match:
        venue = _clean(venue_match.group(1))
        if doi and venue and doi.lower() in venue.lower():
            venue = None

    all_detail = bool(title or doi)
    author_detail = bool(authors)
    parse_quality = "full" if all_detail and author_detail and year else (
        "partial" if all_detail or year or authors else "minimal"
    )
    if not title and doi is None:
        parse_quality = "minimal"
    return ParsedCitation(
        authors=authors,
        title=title,
        venue=venue,
        year=year,
        doi=doi,
        parse_quality=parse_quality,
    )


def extract_references(text: str) -> tuple[list[ExtractedReference], int]:
    entries = _extract_reference_entries(text)
    extra_count = max(0, len(entries) - MAX_REFERENCES)
    entries = entries[:MAX_REFERENCES]
    in_text = extract_in_text_citations(text)
    results: list[ExtractedReference] = []
    for index, entry in enumerate(entries, start=1):
        raw = _clean(entry)[:MAX_REFERENCE_CHARS]
        parsed = parse_citation(raw)
        markers: list[str] = []
        numbered_marker = f"[{index}]"
        if numbered_marker in text:
            markers.append(numbered_marker)
        if parsed.authors:
            for citation in in_text:
                if citation.year is not None and citation.year == parsed.year:
                    first_parsed = parsed.authors[0] if parsed.authors else ""
                    if first_parsed and first_parsed in citation.authors:
                        markers.append(citation.raw_marker)
        elif parsed.year:
            pass
        results.append(
            ExtractedReference(
                raw_text=raw,
                parsed=parsed,
                in_text_markers=sorted(set(markers)),
            )
        )
    return results, extra_count
