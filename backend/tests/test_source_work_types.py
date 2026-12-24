import pytest

from app.services.sources.work_types import normalize_source_work_type


@pytest.mark.parametrize(
    ("raw_type", "expected"),
    [
        ("article", "journal-article"),
        ("review", "journal-article"),
        ("book-review", "journal-article"),
        ("conference-paper", "proceedings"),
        ("conference", "proceedings"),
        ("proceedings", "proceedings"),
        ("book", "book"),
        ("book-series", "book"),
        ("monograph", "book"),
        ("book-chapter", "book-chapter"),
        ("report", "report"),
        ("dissertation", "dissertation"),
        ("preprint", "preprint"),
        ("dataset", "dataset"),
        ("editorial", "other"),
        ("letter", "other"),
        ("erratum", "other"),
        ("other", "other"),
        ("paratext", "other"),
        ("peer-review", "other"),
        ("reference-entry", "other"),
        ("retraction", "other"),
        ("standard", "other"),
        ("supplementary-material", "other"),
        ("unknown", "other"),
    ],
)
def test_openalex_type_mapping(raw_type, expected):
    assert normalize_source_work_type("openalex", raw_type) == expected


@pytest.mark.parametrize(
    ("raw_type", "expected"),
    [
        ("journal-article", "journal-article"),
        ("journal", "journal-article"),
        ("journal-issue", "journal-article"),
        ("journal-volume", "journal-article"),
        ("article", "journal-article"),
        ("review", "journal-article"),
        ("proceedings-article", "proceedings"),
        ("proceedings-paper", "proceedings"),
        ("proceedings", "proceedings"),
        ("conference", "proceedings"),
        ("conference-paper", "proceedings"),
        ("conference-proceedings", "proceedings"),
        ("book", "book"),
        ("book-series", "book"),
        ("edited-book", "book"),
        ("monograph", "book"),
        ("reference-book", "book"),
        ("book-chapter", "book-chapter"),
        ("book-section", "book-chapter"),
        ("report", "report"),
        ("report-series", "report"),
        ("report-component", "report"),
        ("dissertation", "dissertation"),
        ("preprint", "preprint"),
        ("posted-content", "preprint"),
        ("dataset", "dataset"),
        ("database", "dataset"),
        ("editorial", "other"),
        ("journal-editorial", "other"),
        ("letter", "other"),
        ("journal-letter", "other"),
        ("journal-comment", "other"),
        ("peer-review", "other"),
        ("component", "other"),
        ("grant", "other"),
        ("other", "other"),
        ("reference-entry", "other"),
        ("standard", "other"),
        ("erratum", "other"),
        ("retraction", "other"),
        ("unknown", "other"),
    ],
)
def test_crossref_type_mapping(raw_type, expected):
    assert normalize_source_work_type("crossref", raw_type) == expected


@pytest.mark.parametrize("raw_type", [None, "", "  "])
def test_only_missing_source_types_remain_unknown(raw_type):
    assert normalize_source_work_type("openalex", raw_type) is None


def test_unrecognized_nonempty_source_type_maps_to_other():
    assert normalize_source_work_type("crossref", "future-type") == "other"
