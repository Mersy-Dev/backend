from __future__ import annotations

import re
from typing import Literal

SourceTypeApi = Literal["crossref", "openalex"]

_OPENALEX_TYPES = {
    "article": "journal-article",
    "review": "journal-article",
    "book-review": "journal-article",
    "conference-paper": "proceedings",
    "conference": "proceedings",
    "proceedings": "proceedings",
    "book": "book",
    "book-series": "book",
    "monograph": "book",
    "book-chapter": "book-chapter",
    "report": "report",
    "dissertation": "dissertation",
    "preprint": "preprint",
    "dataset": "dataset",
    "editorial": "other",
    "letter": "other",
    "erratum": "other",
    "other": "other",
    "paratext": "other",
    "peer-review": "other",
    "reference-entry": "other",
    "retraction": "other",
    "standard": "other",
    "supplementary-material": "other",
    "unknown": "other",
}

_CROSSREF_TYPES = {
    "journal-article": "journal-article",
    "journal": "journal-article",
    "journal-issue": "journal-article",
    "journal-volume": "journal-article",
    "article": "journal-article",
    "review": "journal-article",
    "proceedings-article": "proceedings",
    "proceedings-paper": "proceedings",
    "proceedings": "proceedings",
    "conference": "proceedings",
    "conference-paper": "proceedings",
    "conference-proceedings": "proceedings",
    "book": "book",
    "book-series": "book",
    "edited-book": "book",
    "monograph": "book",
    "reference-book": "book",
    "book-chapter": "book-chapter",
    "book-section": "book-chapter",
    "report": "report",
    "report-series": "report",
    "report-component": "report",
    "dissertation": "dissertation",
    "preprint": "preprint",
    "posted-content": "preprint",
    "dataset": "dataset",
    "database": "dataset",
    "editorial": "other",
    "journal-editorial": "other",
    "letter": "other",
    "journal-letter": "other",
    "journal-comment": "other",
    "peer-review": "other",
    "component": "other",
    "grant": "other",
    "other": "other",
    "reference-entry": "other",
    "standard": "other",
    "erratum": "other",
    "retraction": "other",
    "unknown": "other",
}


def normalize_source_work_type(
    source_api: SourceTypeApi, work_type: str | None
) -> str | None:
    if not isinstance(work_type, str) or not work_type.strip():
        return None
    normalized = re.sub(r"[\s_]+", "-", work_type.strip().casefold())
    mappings = {
        "openalex": _OPENALEX_TYPES,
        "crossref": _CROSSREF_TYPES,
    }
    return mappings[source_api].get(normalized, "other")
