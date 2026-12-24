"""Manual, network-enabled retrieval probe; never run as part of pytest."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.evidence_retrieval import (
    EmbedFunction,
    RetrievalDiagnostics,
    SearchFunction,
    create_default_retrieval_dependencies,
    retrieve_for_claim,
)
from app.ml.embedding_model import warm_up_embedding_model
from app.services.evidence_dedupe import work_identity
from app.services.sources.base import SourceRecord, normalize_api_doi

_GOLD_PATH = Path(__file__).resolve().parents[1] / "evaluation" / "retrieval_gold.json"


def _format_openalex_cost(cost: float | None) -> str:
    return f"{cost:.6f}" if cost is not None else "cost unavailable"


def _doi_key(value: Any) -> str | None:
    normalized = normalize_api_doi(value)
    return normalized.casefold() if normalized is not None else None


def _source_variant_label(source_api: str, variant: str) -> str:
    if source_api == "openalex_semantic":
        return "openalex/semantic"
    return f"{source_api}/{variant}"


def _arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Manually query configured academic sources and inspect retrieval "
            "candidates. This command uses the network and is not an accuracy test."
        )
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of ranked candidates to print per claim (default: 10).",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        help="Optional path for a JSON copy of the complete probe output.",
    )
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help=(
            "Report source-to-ranking DOI stages and per-stage timings without "
            "printing claim or query text."
        ),
    )
    parser.add_argument(
        "--parallel-claims",
        action="store_true",
        help="Warm up embeddings and diagnose claims with up to 3 workers.",
    )
    args = parser.parse_args(argv)
    if not 5 <= args.top <= 50:
        parser.error("--top must be between 5 and 50")
    if args.parallel_claims and not args.diagnose:
        parser.error("--parallel-claims requires --diagnose")
    return args


def _instrument_searches(
    search_fns: dict[str, SearchFunction],
) -> tuple[dict[str, SearchFunction], dict[str, Any]]:
    lock = threading.Lock()
    observations: dict[str, Any] = {
        "queries": [],
        "counts": {},
        "work_types": {},
    }

    def wrap(api_name: str, search_fn: SearchFunction) -> SearchFunction:
        def observed_search(query: str, limit: int) -> list[SourceRecord]:
            with lock:
                observations["queries"].append(
                    {"source": api_name, "query": query, "limit": limit}
                )
            records = search_fn(query, limit)
            with lock:
                observations["counts"][api_name] = (
                    observations["counts"].get(api_name, 0) + len(records)
                )
                types = observations["work_types"].setdefault(api_name, set())
                types.update(
                    record.work_type
                    for record in records
                    if record.work_type is not None
                )
            return records

        return observed_search

    return (
        {
            api_name: wrap(api_name, search_fn)
            for api_name, search_fn in search_fns.items()
        },
        observations,
    )


def _claim_result(
    entry: dict[str, Any],
    top: int,
    claim_number: int,
) -> dict[str, Any]:
    diagnostics = RetrievalDiagnostics()
    search_fns, embed_fn, enrich_fn = create_default_retrieval_dependencies(
        diagnostics.record_source_search,
        diagnostics.record_openalex_cost,
    )

    started_at = time.monotonic()
    result = retrieve_for_claim(
        entry["claim"],
        None,
        search_fns=search_fns,
        embed_fn=embed_fn,
        enrich_fn=enrich_fn,
        top_k=top,
        diagnostics=diagnostics,
    )
    elapsed = time.monotonic() - started_at

    candidates = [
        {
            "source": item.record.source_api,
            "rank": item.rank,
            "title": item.record.title,
            "year": item.record.year,
            "doi": item.record.doi,
            "title_only": item.passage.title_only,
            "relevance": round(item.relevance, 4),
        }
        for item in result.evidence
    ]
    relevant_ranks: dict[str, int | None] = {}
    for doi in entry["relevant_dois"]:
        relevant_ranks[doi] = next(
            (
                item["rank"]
                for item in candidates
                if isinstance(item["doi"], str)
                and item["doi"].casefold() == doi.casefold()
            ),
            None,
        )

    return {
        "claim_number": claim_number,
        "relevant_dois": entry["relevant_dois"],
        "per_source_counts": {
            source: sum(
                len(item.records)
                for item in diagnostics.source_searches
                if item.source_api == source
            )
            for source in (
                "crossref",
                "openalex",
                "openalex_semantic",
                "semantic_scholar",
                "europe_pmc",
            )
        },
        "work_types": {
            source: sorted(
                {
                    record.work_type
                    for item in diagnostics.source_searches
                    if item.source_api == source
                    or (
                        source == "openalex"
                        and item.source_api == "openalex_semantic"
                    )
                    for record in item.records
                    if record.work_type is not None
                }
            )
            for source in ("openalex", "crossref")
        },
        "openalex_cost_usd": diagnostics.openalex_cost_usd,
        "passages_before_embedding": diagnostics.passages_before_embedding,
        "passages_after_embedding": diagnostics.passages_after_embedding,
        "semantic_scholar_snippet_works": (
            diagnostics.semantic_scholar_snippet_works
        ),
        "semantic_scholar_snippet_doi_count": (
            diagnostics.semantic_scholar_snippet_doi_count
        ),
        "source_searches": [
            {
                "source": item.source_api,
                "variant": item.query_variant,
                "count": len(item.records),
                "cache_hit": item.cache_hit,
                "seconds": item.seconds,
            }
            for item in diagnostics.source_searches
        ],
        "sources_queried": result.sources_queried,
        "sources_failed": result.sources_failed,
        "seconds": round(elapsed, 3),
        "candidates": candidates,
        "relevant_ranks": relevant_ranks,
        "any_relevant_in_top_5": any(
            rank is not None and rank <= 5 for rank in relevant_ranks.values()
        ),
    }


def _diagnose_doi(
    doi: str,
    diagnostics: RetrievalDiagnostics,
    top_k: int,
) -> None:
    source_matches = [
        observation
        for observation in diagnostics.source_searches
        if any(_doi_key(record.doi) == _doi_key(doi) for record in observation.records)
    ]
    merged_records = [
        record
        for record in diagnostics.merged_records
        if _doi_key(record.doi) == _doi_key(doi)
    ]
    merged_record = next(
        iter(merged_records),
        None,
    )
    source_references = {
        (record.source_api, record.external_id) for record in merged_records
    }
    work_identities = {work_identity(record) for record in merged_records}
    passages = (
        [
            passage
            for passage in diagnostics.passages
            if (
                passage.source_ref.source_api,
                passage.source_ref.external_id,
            )
            in source_references
        ]
        if merged_record is not None
        else []
    )
    prefiltered_references = {
        (passage.source_ref.source_api, passage.source_ref.external_id)
        for passage in diagnostics.passages_after_prefilter
    }
    if not passages:
        prefilter_status = "not applicable"
    else:
        prefilter_status = str(
            not any(
                (
                    passage.source_ref.source_api,
                    passage.source_ref.external_id,
                )
                in prefiltered_references
                for passage in passages
            )
        )
    passage_rankings = [
        item
        for item in diagnostics.passage_rankings
        if (
            item.passage.source_ref.source_api,
            item.passage.source_ref.external_id,
        )
        in source_references
    ]
    best = max(passage_rankings, key=lambda item: item.relevance, default=None)
    work_ranking = next(
        (
            observation
            for observation in diagnostics.work_rankings
            if work_identity(observation.record) in work_identities
        ),
        None,
    )

    if not source_matches:
        lost_stage = "never returned by any source"
    elif merged_record is None:
        lost_stage = "lost in merge"
    elif not passages:
        lost_stage = "no abstract or extractable title passage"
    elif best is not None and best.disposition == "below_min_relevance":
        lost_stage = "below min_relevance"
    elif work_ranking is None and best is not None:
        lost_stage = best.disposition
    elif work_ranking is None:
        lost_stage = "below min_relevance or suppressed as a near-duplicate"
    elif work_ranking.rank > top_k:
        lost_stage = "outranked"
    else:
        lost_stage = f"retained at work rank {work_ranking.rank}"

    query_descriptions = ", ".join(
        _source_variant_label(item.source_api, item.query_variant)
        for item in source_matches
    ) or "none"
    print(f"  DOI {doi}: returned by {query_descriptions}")
    print(
        "    merged="
        f"{merged_record is not None}; abstract_present="
        f"{bool(merged_record and merged_record.abstract)}; "
        f"passages_extracted={len(passages)}; "
        f"title_only_passages={sum(passage.title_only for passage in passages)}"
    )
    if best is not None:
        rank_text = (
            str(work_ranking.rank)
            if work_ranking is not None
            else "not in ranked work list"
        )
        print(
            f"    best_passage_relevance={best.relevance:.4f}; "
            f"pre_cut_work_rank={rank_text}; "
            f"passage_disposition={best.disposition}"
        )
    print(f"    removed_by_prefilter={prefilter_status}")
    print(f"    stage={lost_stage}")


def _diagnose_claim(
    entry: dict[str, Any],
    claim_number: int,
    *,
    embed_fn: EmbedFunction,
    embedding_state: dict[str, Any],
    embedding_lock: threading.Lock,
) -> dict[str, Any]:
    diagnostics = RetrievalDiagnostics()

    def observe_embed(texts: list[str]):
        with embedding_lock:
            is_cold = not embedding_state["called"]
            embedding_state["called"] = True
        started_at = time.perf_counter()
        vectors = embed_fn(texts)
        elapsed = time.perf_counter() - started_at
        embedding_state["calls"].append((claim_number, is_cold, elapsed))
        return vectors

    search_fns, _, enrich_fn = create_default_retrieval_dependencies(
        diagnostics.record_source_search,
        diagnostics.record_openalex_cost,
    )
    result = retrieve_for_claim(
        entry["claim"],
        None,
        search_fns=search_fns,
        embed_fn=observe_embed,
        enrich_fn=enrich_fn,
        diagnostics=diagnostics,
    )
    return {
        "diagnostics": diagnostics,
        "result": result,
    }


def _print_diagnostic(
    entry: dict[str, Any],
    claim_number: int,
    diagnostic_result: dict[str, Any],
    embedding_calls: list[tuple[int, bool, float]],
    top_k: int,
) -> None:
    diagnostics: RetrievalDiagnostics = diagnostic_result["diagnostics"]
    print(f"\nCLAIM #{claim_number}")
    print("Source query results (query text omitted):")
    source_order = {
        "crossref": 0,
        "openalex": 1,
        "openalex_semantic": 2,
        "semantic_scholar": 3,
        "europe_pmc": 4,
    }
    variant_order = {
        "keyword": 0,
        "generic": 1,
        "natural": 2,
        "semantic": 3,
        "other": 4,
    }
    for observation in sorted(
        diagnostics.source_searches,
        key=lambda item: (
            source_order.get(item.source_api, 9),
            variant_order.get(item.query_variant, 9),
        ),
    ):
        doi_matches = [
            doi
            for doi in entry["relevant_dois"]
            if any(
                _doi_key(record.doi) == _doi_key(doi)
                for record in observation.records
            )
        ]
        match_text = ", ".join(doi_matches) if doi_matches else "none"
        cache_text = (
            "unknown"
            if observation.cache_hit is None
            else "hit"
            if observation.cache_hit
            else "miss"
        )
        print(
            f"  {_source_variant_label(observation.source_api, observation.query_variant)}: "
            f"results={len(observation.records)}; labelled_DOI={match_text}; "
            f"cache={cache_text}; seconds={observation.seconds:.3f}"
        )

    if claim_number == 1:
        print("Raw returned titles for Dartmouth claim (first 10 per source):")
        titles_by_source: dict[str, list[str]] = {}
        for observation in sorted(
            diagnostics.source_searches,
            key=lambda item: (
                source_order.get(item.source_api, 9),
                variant_order.get(item.query_variant, 9),
            ),
        ):
            titles_by_source.setdefault(observation.source_api, []).extend(
                record.title for record in observation.records
            )
        for source_api in source_order:
            print(f"  {source_api}:")
            for title in titles_by_source.get(source_api, [])[:10]:
                print(f"    {title}")
        print("Top 12 work rankings for Dartmouth:")
        for observation in diagnostics.work_rankings[:12]:
            record = observation.record
            passage = next(
                (
                    p
                    for p in diagnostics.passage_rankings
                    if p.passage.source_ref.external_id == record.external_id
                ),
                None,
            )
            print(
                f"  rank={observation.rank}; title={record.title}; "
                f"DOI={record.doi or '-'}; "
                f"cosine={passage.embedding_score if passage else 0.0:.4f}; "
                f"lexical={passage.lexical_score if passage else 0.0:.4f}; "
                f"relevance={observation.best_relevance:.4f}; "
                f"title_only={passage.passage.title_only if passage else False}; "
                f"work_type={record.work_type or 'unknown'}"
            )

    for doi in entry["relevant_dois"]:
        _diagnose_doi(doi, diagnostics, top_k)

    embed_call = next(
        (call for call in embedding_calls if call[0] == claim_number),
        None,
    )
    if embed_call is None:
        embedding_text = "not called"
    elif embed_call[1]:
        embedding_text = f"cold first call={embed_call[2]:.3f}s"
    else:
        embedding_text = f"warm call={embed_call[2]:.3f}s"
    print("Stage timings (seconds):")
    print(f"  query_building={diagnostics.query_building_seconds:.3f}")
    print(
        "  source_search_sum="
        f"{sum(item.seconds for item in diagnostics.source_searches):.3f} "
        "(parallel calls overlap; see per-query timings above)"
    )
    print(
        f"  source_search_wall={diagnostics.source_search_seconds:.3f}"
    )
    print(f"  enrichment={diagnostics.enrichment_seconds:.3f}")
    print(
        "  passages_embedded="
        f"{diagnostics.passages_before_embedding} before prefilter; "
        f"{diagnostics.passages_after_embedding} after prefilter"
    )
    print(
        f"  passage_extraction={diagnostics.passage_extraction_seconds:.3f}"
    )
    print(
        f"  embedding={embedding_text}; "
        f"ranking_excluding_embedding={diagnostics.ranking_seconds:.3f}"
    )
    print(f"  total={diagnostics.total_seconds:.3f}")
    print(
        "  openalex_cost_usd="
        f"{_format_openalex_cost(diagnostics.openalex_cost_usd)}"
    )
    print(
        "  source_query_counts="
        f"started={diagnostics.queries_started}; "
        f"finished={diagnostics.queries_finished}; "
        f"cut_off={diagnostics.queries_cut_off}"
    )
    print(
        "  waits="
        f"rate_limiter={diagnostics.rate_limiter_wait_seconds:.3f}s; "
        f"semantic_throttle={diagnostics.semantic_throttle_wait_seconds:.3f}s"
    )
    print(
        "  semantic_scholar_snippet_works="
        f"{diagnostics.semantic_scholar_snippet_works}; "
        "with_DOI="
        f"{diagnostics.semantic_scholar_snippet_doi_count}"
    )


def _run_diagnostic(
    entries: list[dict[str, Any]],
    top_k: int = 5,
    parallel_claims: bool = False,
) -> None:
    print(
        "MANUAL RETRIEVAL DIAGNOSIS - real external APIs; "
        "not an accuracy result."
    )
    embedding_state: dict[str, Any] = {"called": False, "calls": []}
    embedding_lock = threading.Lock()
    _, embed_fn, _ = create_default_retrieval_dependencies()
    claim_numbers = list(enumerate(entries, start=1))
    if parallel_claims:
        warmup_started = time.perf_counter()
        warm_up_embedding_model()
        embedding_state["called"] = True
        print(
            "Session embedding warm-up="
            f"{time.perf_counter() - warmup_started:.3f}s"
        )
        with ThreadPoolExecutor(
            max_workers=3,
            thread_name_prefix="retrieval-probe-claim",
        ) as executor:
            futures = {
                claim_number: executor.submit(
                    _diagnose_claim,
                    entry,
                    claim_number,
                    embed_fn=embed_fn,
                    embedding_state=embedding_state,
                    embedding_lock=embedding_lock,
                )
                for claim_number, entry in claim_numbers
            }
            results = {
                claim_number: future.result()
                for claim_number, future in futures.items()
            }
    else:
        results = {
            claim_number: _diagnose_claim(
                entry,
                claim_number,
                embed_fn=embed_fn,
                embedding_state=embedding_state,
                embedding_lock=embedding_lock,
            )
            for claim_number, entry in claim_numbers
        }

    for claim_number, entry in claim_numbers:
        _print_diagnostic(
            entry,
            claim_number,
            results[claim_number],
            embedding_state["calls"],
            top_k,
        )


def _print_result(result: dict[str, Any], top: int) -> None:
    print(f"\nCLAIM #{result['claim_number']}")
    counts = ", ".join(
        f"{source}={count}"
        for source, count in result["per_source_counts"].items()
    )
    print(f"Per-source returned record counts: {counts}")
    print(f"Wall-clock seconds: {result['seconds']:.3f}")
    if result["sources_failed"]:
        print(f"Source failures: {result['sources_failed']}")
    print(f"Top {top} distinct works:")
    for candidate in result["candidates"][:top]:
        print(
            "  "
            f"{candidate['source']} rank={candidate['rank']} "
            f"title={candidate['title']} year={candidate['year']} "
            f"DOI={candidate['doi']} title_only={candidate['title_only']} "
            f"relevance={candidate['relevance']}"
        )
    print(
        "Passages embedded="
        f"{result['passages_before_embedding']} before prefilter, "
        f"{result['passages_after_embedding']} after; "
        "OpenAlex cost USD="
        f"{_format_openalex_cost(result['openalex_cost_usd'])}"
    )
    print(
        "Semantic Scholar snippet works="
        f"{result['semantic_scholar_snippet_works']}; "
        f"with DOI={result['semantic_scholar_snippet_doi_count']}"
    )
    if result["relevant_dois"]:
        for doi, rank in result["relevant_ranks"].items():
            rank_text = str(rank) if rank is not None else "not found"
            print(f"Relevant DOI {doi}: rank {rank_text}")
        print(f"Any labelled DOI in top 5: {result['any_relevant_in_top_5']}")
    else:
        print("No labelled relevant DOI; results are printed for hand labelling.")


def main(argv: list[str] | None = None) -> None:
    args = _arguments(argv)
    entries = json.loads(_GOLD_PATH.read_text(encoding="utf-8"))
    if args.diagnose:
        _run_diagnostic(
            entries,
            top_k=5,
            parallel_claims=args.parallel_claims,
        )
        return
    print(
        "MANUAL RETRIEVAL PROBE - uses real external APIs; "
        "small tuning sample, not an accuracy result."
    )
    all_results = []
    for claim_number, entry in enumerate(entries, start=1):
        result = _claim_result(entry, args.top, claim_number)
        all_results.append(result)
        _print_result(result, args.top)

    types_by_source: dict[str, set[str]] = {"openalex": set(), "crossref": set()}
    for result in all_results:
        for source, values in result["work_types"].items():
            types_by_source[source].update(values)
    print("\nDistinct OpenAlex work_type values:")
    print("  " + (", ".join(sorted(types_by_source["openalex"])) or "(none observed)"))
    print("Distinct Crossref work_type values:")
    print("  " + (", ".join(sorted(types_by_source["crossref"])) or "(none observed)"))

    print("\nSummary (tiny probe only; not an accuracy result):")
    print("Claim | Labelled DOI in top 5 | Relevant DOI ranks | Seconds")
    for result in all_results:
        ranks = ", ".join(
            f"{doi}: {rank if rank is not None else 'not found'}"
            for doi, rank in result["relevant_ranks"].items()
        ) or "unlabelled"
        top_five = (
            str(result["any_relevant_in_top_5"])
            if result["relevant_dois"]
            else "not labelled"
        )
        print(
            f"Claim #{result['claim_number']} | {top_five} | {ranks} | "
            f"{result['seconds']:.3f}"
        )

    if args.json_path is not None:
        payload = {
            "is_accuracy_result": False,
            "top": args.top,
            "results": all_results,
            "distinct_work_types": {
                source: sorted(values) for source, values in types_by_source.items()
            },
        }
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
