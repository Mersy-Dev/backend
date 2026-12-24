from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .sources.base import SourceRecord

_WORK_TYPE_BASES = {
    "journal-article": (0.7, "journal article"),
    "proceedings": (0.65, "conference proceedings"),
    "proceedings-article": (0.65, "conference proceedings"),
    "proceedings-paper": (0.65, "conference proceedings"),
    "conference": (0.65, "conference publication"),
    "conference-paper": (0.65, "conference publication"),
    "conference-proceedings": (0.65, "conference proceedings"),
    "book": (0.6, "book"),
    "book-chapter": (0.6, "book chapter"),
    "report": (0.5, "report"),
    "dissertation": (0.5, "dissertation"),
    "preprint": (0.4, "preprint"),
    "posted-content": (0.4, "posted content"),
    "dataset": (0.3, "dataset"),
    "other": (0.3, "other work type"),
    "unknown": (0.3, "unknown work type"),
}
_CITATION_SCALE = 1000
_MAX_CITATION_BONUS = 0.1


@dataclass(frozen=True)
class CredibilityScore:
    score: float
    reason: str
    flags: list[str]


def _normalise_work_type(work_type: str | None) -> str:
    if not isinstance(work_type, str) or not work_type.strip():
        return "unknown"
    return re.sub(r"\s+", "-", work_type.strip().casefold().replace("_", "-"))


def _citation_bonus(cited_by_count: int | None) -> float:
    if type(cited_by_count) is not int or cited_by_count <= 0:
        return 0.0
    if cited_by_count >= _CITATION_SCALE:
        return _MAX_CITATION_BONUS
    ratio = math.log1p(cited_by_count) / math.log1p(_CITATION_SCALE)
    return min(_MAX_CITATION_BONUS, _MAX_CITATION_BONUS * ratio)


def score_source(record: SourceRecord) -> CredibilityScore:
    """Return a draft ranking heuristic; this score is not a truth probability."""
    work_type = _normalise_work_type(record.work_type)
    base_score, type_label = _WORK_TYPE_BASES.get(
        work_type, _WORK_TYPE_BASES["unknown"]
    )
    flags: list[str] = []
    if work_type in {"preprint", "posted-content"}:
        flags.append("preprint")
    elif work_type == "unknown" or work_type not in _WORK_TYPE_BASES:
        flags.append("unknown_type")

    has_doi = isinstance(record.doi, str) and bool(record.doi.strip())
    has_venue = isinstance(record.venue, str) and bool(record.venue.strip())
    has_abstract = isinstance(record.abstract, str) and bool(record.abstract.strip())
    has_citation_count = (
        type(record.cited_by_count) is int and record.cited_by_count >= 0
    )
    if not has_doi:
        flags.append("no_doi")
    if not has_venue:
        flags.append("no_venue")
    if not has_abstract:
        flags.append("no_abstract")
    if not has_citation_count:
        flags.append("no_citation_count")
    if record.is_retracted is None:
        flags.append("retraction_status_unknown")

    if record.is_retracted is True:
        flags.insert(0, "retracted")
        return CredibilityScore(
            score=0.0,
            reason="Reported as retracted; credibility score set to 0.00.",
            flags=flags,
        )

    doi_bonus = 0.05 if has_doi else 0.0
    venue_bonus = 0.05 if has_venue else 0.0
    citation_bonus = _citation_bonus(record.cited_by_count)
    score = round(min(1.0, base_score + doi_bonus + venue_bonus + citation_bonus), 4)

    reason_parts = [f"{type_label} base score {base_score:.2f}"]
    if has_doi:
        reason_parts.append("DOI adds 0.05")
    if has_venue:
        reason_parts.append("venue adds 0.05")
    if citation_bonus:
        reason_parts.append(f"citation count adds {citation_bonus:.4f} (log-scaled)")
    elif record.cited_by_count == 0:
        reason_parts.append("0 citations add no score")
    if "preprint" in flags:
        reason_parts.append("preprints receive a lower base score")
    if flags:
        missing_fields = [
            flag.removeprefix("no_")
            for flag in flags
            if flag.startswith("no_")
        ]
        if missing_fields:
            reason_parts.append(
                "missing "
                + ", ".join(field.replace("_", " ") for field in missing_fields)
            )
    return CredibilityScore(
        score=score,
        reason="; ".join(reason_parts) + ".",
        flags=flags,
    )
