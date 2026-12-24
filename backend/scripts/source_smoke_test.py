import argparse
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.sources.base import SourceRecord, SourceUnavailableError
from app.services.sources.crossref import search as search_crossref
from app.services.sources.europe_pmc import search as search_europe_pmc
from app.services.sources.openalex import search as search_openalex
from app.services.sources.semantic_scholar import search as search_semantic_scholar

_DEFAULT_QUERY = "Dartmouth Summer Research Project on Artificial Intelligence 1956"
_SOURCES: dict[str, Callable[[str, int], list[SourceRecord]]] = {
    "crossref": search_crossref,
    "openalex": search_openalex,
    "semantic_scholar": search_semantic_scholar,
    "europe_pmc": search_europe_pmc,
}


def _show_results(
    source_api: str,
    search: Callable[[str, int], list[SourceRecord]],
    query: str,
) -> None:
    try:
        records = search(query, 3)
    except SourceUnavailableError as error:
        print(f"{source_api}\t{type(error).__name__}: {error}")
        return

    for record in records[:3]:
        print(
            "\t".join(
                (
                    source_api,
                    record.title,
                    str(record.year or ""),
                    record.doi or "",
                    record.url or "",
                )
            )
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Manually check academic API access.")
    parser.add_argument(
        "--sources",
        default="crossref,openalex",
        help="Comma-separated sources: crossref,openalex,semantic_scholar,europe_pmc",
    )
    parser.add_argument("--query", default=_DEFAULT_QUERY)
    args = parser.parse_args(argv)
    sources = [source.strip().casefold() for source in args.sources.split(",")]
    unknown_sources = [source for source in sources if source not in _SOURCES]
    if not sources or unknown_sources:
        parser.error(f"unknown or empty source list: {', '.join(unknown_sources)}")
    for source in sources:
        _show_results(source, _SOURCES[source], args.query)


if __name__ == "__main__":
    main()
