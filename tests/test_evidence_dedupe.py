from copy import deepcopy

from app.services.evidence_dedupe import merge_records
from app.services.sources.base import SourceRecord


def _record(
    source_api="crossref",
    *,
    external_id="synthetic-id",
    title="Synthetic academic work",
    year=2020,
    doi=None,
    abstract=None,
    venue=None,
    url=None,
    cited_by_count=None,
    is_retracted=None,
    also_found_in=None,
):
    return SourceRecord(
        source_api=source_api,
        external_id=external_id,
        title=title,
        authors=["Casey Example"],
        year=year,
        doi=doi,
        abstract=abstract,
        venue=venue,
        url=url,
        cited_by_count=cited_by_count,
        is_retracted=is_retracted,
        also_found_in=[] if also_found_in is None else also_found_in,
    )


def test_same_validated_doi_merges_across_sources_and_fills_missing_fields():
    crossref_record = _record(
        doi="10.1234/SYNTHETIC-DOI",
        venue="Synthetic Journal",
        url="https://example.invalid/synthetic",
        cited_by_count=20,
    )
    openalex_record = _record(
        "openalex",
        external_id="openalex-synthetic",
        doi="10.1234/synthetic-doi",
        abstract="Synthetic abstract text.",
        cited_by_count=4,
    )

    merged = merge_records([crossref_record, openalex_record])

    assert len(merged) == 1
    assert merged[0].source_api == "openalex"
    assert merged[0].abstract == "Synthetic abstract text."
    assert merged[0].venue == "Synthetic Journal"
    assert merged[0].doi == "10.1234/synthetic-doi"
    assert merged[0].url == "https://example.invalid/synthetic"
    assert merged[0].also_found_in == ["crossref"]


def test_same_title_and_year_merge_without_doi():
    first = _record(title="A Study: on Synthetic Data", year=2021)
    second = _record(
        "openalex",
        title="a study on synthetic data",
        year=2021,
        abstract="Synthetic abstract.",
    )

    merged = merge_records([first, second])

    assert len(merged) == 1
    assert merged[0].abstract == "Synthetic abstract."
    assert merged[0].also_found_in == ["crossref"]


def test_different_years_do_not_merge():
    first = _record(title="A Study on Synthetic Data", year=2021)
    second = _record(
        "openalex",
        title="A Study on Synthetic Data",
        year=2022,
    )

    assert len(merge_records([first, second])) == 2


def test_merged_groups_keep_first_occurrence_order():
    first_group = _record(doi="10.1234/first")
    second_work = _record(
        "openalex",
        external_id="second-work",
        doi="10.1234/second",
    )
    later_primary = _record(
        "openalex",
        external_id="later-primary",
        doi="10.1234/first",
        abstract="Synthetic abstract.",
    )

    merged = merge_records([first_group, second_work, later_primary])

    assert [record.external_id for record in merged] == [
        "later-primary",
        "second-work",
    ]


def test_retraction_from_any_duplicate_propagates():
    first = _record(doi="10.1234/synthetic", is_retracted=False)
    second = _record(
        "openalex",
        doi="10.1234/synthetic",
        is_retracted=True,
    )

    merged = merge_records([first, second])

    assert len(merged) == 1
    assert merged[0].is_retracted is True


def test_primary_prefers_abstract_then_higher_citation_count():
    no_abstract_high_count = _record(
        "crossref",
        doi="10.1234/synthetic",
        cited_by_count=1000,
    )
    abstract_low_count = _record(
        "openalex",
        external_id="abstract-record",
        doi="10.1234/synthetic",
        abstract="Available abstract.",
        cited_by_count=2,
    )
    abstract_high_count = _record(
        "semantic_scholar",
        external_id="high-count-record",
        doi="10.1234/synthetic",
        abstract="Another available abstract.",
        cited_by_count=3,
    )

    merged = merge_records(
        [no_abstract_high_count, abstract_low_count, abstract_high_count]
    )

    assert len(merged) == 1
    assert merged[0].external_id == "high-count-record"
    assert merged[0].abstract == "Another available abstract."
    assert merged[0].also_found_in == ["crossref", "openalex"]


def test_inputs_are_not_mutated_and_empty_list_stays_empty():
    original = _record(
        doi="10.1234/synthetic",
        also_found_in=["openalex"],
    )
    duplicate = _record(
        "openalex",
        doi="10.1234/synthetic",
        abstract="Synthetic abstract.",
    )
    originals_before = deepcopy([original, duplicate])

    merged = merge_records([original, duplicate])

    assert original == originals_before[0]
    assert duplicate == originals_before[1]
    assert merged[0] is not original
    assert merged[0].authors is not original.authors
    assert merged[0].also_found_in == ["crossref"]
    assert merge_records([]) == []
