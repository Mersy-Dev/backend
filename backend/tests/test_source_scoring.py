import math

import pytest

from app.services.source_scoring import score_source
from app.services.sources.base import SourceRecord


def make_record(**overrides):
    values = {
        "source_api": "crossref",
        "external_id": "10.0000/synthetic-score",
        "title": "Synthetic source record",
        "authors": [],
        "venue": None,
        "doi": None,
        "abstract": None,
        "cited_by_count": None,
        "is_retracted": False,
        "work_type": None,
    }
    values.update(overrides)
    return SourceRecord(**values)


@pytest.mark.parametrize(
    ("work_type", "expected"),
    [
        ("journal-article", 0.7),
        ("proceedings", 0.65),
        ("conference", 0.65),
        ("book", 0.6),
        ("book-chapter", 0.6),
        ("report", 0.5),
        ("dissertation", 0.5),
        ("preprint", 0.4),
        ("posted-content", 0.4),
        ("dataset", 0.3),
        ("other", 0.3),
        (None, 0.3),
    ],
)
def test_work_type_base_scores(work_type, expected):
    result = score_source(make_record(work_type=work_type))

    assert result.score == expected
    assert result.reason
    assert 0.0 <= result.score <= 1.0


def test_doi_venue_and_log_scaled_citation_bonuses_are_applied():
    result = score_source(
        make_record(
            work_type="journal-article",
            doi="10.0000/synthetic",
            venue="Synthetic Journal",
            abstract="Synthetic abstract.",
            cited_by_count=120,
        )
    )
    expected_citation_bonus = 0.1 * math.log1p(120) / math.log1p(1000)

    assert result.score == round(0.7 + 0.05 + 0.05 + expected_citation_bonus, 4)
    assert "DOI adds 0.05" in result.reason
    assert "venue adds 0.05" in result.reason
    assert "log-scaled" in result.reason


def test_retracted_source_scores_zero():
    result = score_source(
        make_record(
            work_type="journal-article",
            doi="10.0000/synthetic",
            venue="Synthetic Journal",
            abstract="Synthetic abstract.",
            cited_by_count=500,
            is_retracted=True,
        )
    )

    assert result.score == 0.0
    assert "retracted" in result.flags
    assert "retracted" in result.reason.casefold()


def test_missing_fields_add_flags_without_raising():
    result = score_source(make_record(work_type="journal-article"))

    assert result.score == 0.7
    assert {"no_doi", "no_venue", "no_abstract", "no_citation_count"} <= set(
        result.flags
    )
    assert result.reason


def test_missing_work_type_and_retraction_status_add_flags():
    result = score_source(
        make_record(work_type=None, is_retracted=None)
    )

    assert "unknown_type" in result.flags
    assert "retraction_status_unknown" in result.flags


def test_citation_bonus_is_log_scaled_and_capped():
    zero = score_source(make_record(work_type="journal-article", cited_by_count=0))
    ten = score_source(make_record(work_type="journal-article", cited_by_count=10))
    hundred = score_source(
        make_record(work_type="journal-article", cited_by_count=100)
    )
    saturated = score_source(
        make_record(work_type="journal-article", cited_by_count=1000)
    )
    above_saturation = score_source(
        make_record(work_type="journal-article", cited_by_count=100_000)
    )

    assert zero.score == 0.7
    assert zero.score < ten.score < hundred.score < saturated.score
    assert saturated.score == above_saturation.score == 0.8


def test_score_and_reason_are_deterministic():
    record = make_record(
        work_type="preprint",
        cited_by_count=12,
        abstract="Synthetic abstract.",
    )

    assert score_source(record) == score_source(record)
