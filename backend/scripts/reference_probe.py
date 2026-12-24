from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.citation_extraction import parse_citation
from app.services import reference_checker


def _short(value: str | None) -> str | None:
    return value[:80] if value is not None else None


def _diagnostic_field_checks(field_checks: list[dict]) -> list[dict]:
    shortened = []
    for check in field_checks:
        item = dict(check)
        if item["field"] == "title":
            item["cited_value"] = _short(item["cited_value"])
            item["found_value"] = _short(item["found_value"])
        elif item["field"] == "authors":
            item["cited_value"] = [
                _short(author) for author in item["cited_value"]
            ]
            item["found_value"] = [
                _short(author) for author in item["found_value"]
            ]
        shortened.append(item)
    return shortened


def _check_with_source_counts(parsed) -> tuple[reference_checker.ReferenceCheck, dict]:
    counts: dict[str, int | str] = {}
    original_getters = {
        "crossref": reference_checker.crossref.get_by_doi,
        "openalex": reference_checker.openalex.get_by_doi,
    }
    original_search = reference_checker.cached_search

    def track_getter(source: str, getter):
        def tracked(doi: str):
            try:
                record = getter(doi)
            except Exception:
                counts[f"{source}-doi"] = "unavailable"
                raise
            counts[f"{source}-doi"] = int(record is not None)
            return record

        return tracked

    def track_search(search_fn, source: str, *args, **kwargs):
        try:
            records = original_search(search_fn, source, *args, **kwargs)
        except Exception:
            counts[f"{source}-search"] = "unavailable"
            raise
        counts[f"{source}-search"] = len(records)
        return records

    reference_checker.crossref.get_by_doi = track_getter(
        "crossref", original_getters["crossref"]
    )
    reference_checker.openalex.get_by_doi = track_getter(
        "openalex", original_getters["openalex"]
    )
    reference_checker.cached_search = track_search
    try:
        result = reference_checker.check_one_reference(
            parsed.title,
            parsed.authors,
            parsed.venue,
            parsed.year,
            parsed.doi,
        )
    finally:
        reference_checker.crossref.get_by_doi = original_getters["crossref"]
        reference_checker.openalex.get_by_doi = original_getters["openalex"]
        reference_checker.cached_search = original_search
    return result, counts


def _gold_references() -> list[dict]:
    path = Path(__file__).resolve().parents[1] / "evaluation" / "reference_gold.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    references = data.get("references") if isinstance(data, dict) else None
    if not isinstance(references, list) or len(references) != 18:
        raise ValueError("Reference gold set must contain 18 citations")
    return references


def _construct_set(gold: list[dict]) -> list[dict]:
    entries = list(gold[:6])
    entries.extend(
        [
            {
                **gold[0],
                "citation": re.sub(
                    r"\((18\d{2}|19\d{2}|20\d{2}|21\d{2})\)",
                    lambda match: f"({int(match.group(1)) + 1})",
                    gold[0]["citation"],
                    count=1,
                ),
                "label": "wrong year",
                "expected": "partial",
            },
            {
                **gold[1],
                "citation": re.sub(
                    r"^He(?=,)",
                    "Wrongauthor",
                    gold[1]["citation"],
                    count=1,
                ),
                "label": "wrong author",
                "expected": "partial",
            },
            {
                **gold[2],
                "citation": re.sub(
                    r"(?i)DOI:\s*\S+",
                    f"DOI: {gold[3]['record_doi']}",
                    gold[2]["citation"],
                    count=1,
                ),
                "label": "DOI replaced",
                "expected": "not_located",
            },
        ]
    )
    for index in range(3):
        entries.append(
            {
                "citation": (
                    f"Imaginary Author {index + 1} (209{index}). "
                    f"Fictional Study of Unrecorded Phenomenon {index + 1}."
                ),
                "record_doi": None,
                "label": "fabricated-looking",
                "expected": "not_located",
            }
        )
    entries.extend(gold[6:])
    return entries


def main() -> None:
    entries = _construct_set(_gold_references())
    lines = [
        "Constructed test set; not an accuracy result for real student references."
    ]
    for index, item in enumerate(entries, start=1):
        parsed = parse_citation(item["citation"])
        result, source_counts = _check_with_source_counts(parsed)
        found_doi = (
            result.matched_record.get("doi")
            if result.matched_record is not None
            else None
        )
        differences = [
            {
                "field": check["field"],
                "result": check["result"],
                "similarity": check["similarity"],
                "threshold": check["threshold"],
            }
            for check in result.field_checks
            if check["result"] in {"different", "partial"}
        ]
        lines.append(
            f"{index:02d} | {item['label']} | expected={item['expected']} "
            f"| actual={result.match_status} | DOI found={found_doi or 'none'} "
            f"| title={(parsed.title or 'none')[:80]} "
            f"| differences={json.dumps(differences, ensure_ascii=True)}"
        )
        if index in {1, 5, 6}:
            chosen = result.matched_record
            route = (
                "DOI lookup"
                if parsed.doi and not any(
                    source.endswith("-search") for source in source_counts
                )
                else "DOI lookup -> bibliographic search"
                if parsed.doi
                else "bibliographic search"
            )
            chosen_summary = None
            if chosen is not None:
                chosen_summary = {
                    "title": _short(chosen.get("title")),
                    "first_author_surname": (
                        chosen.get("authors", [""])[0].split()[-1][:80]
                        if chosen.get("authors")
                        else None
                    ),
                    "year": chosen.get("year"),
                    "venue": _short(chosen.get("venue")),
                    "doi": chosen.get("doi"),
                }
            lines.append(
                f"DIAGNOSTIC {index:02d} | raw citation={item['citation']}"
            )
            lines.append(
                "  parsed="
                + json.dumps(
                    {
                        "title": _short(parsed.title),
                        "authors": [_short(author) for author in parsed.authors],
                        "year": parsed.year,
                        "venue": _short(parsed.venue),
                        "doi_present": parsed.doi is not None,
                    },
                    ensure_ascii=True,
                )
            )
            lines.append(
                f"  route={route} | candidates_by_source="
                f"{json.dumps(source_counts, ensure_ascii=True)}"
            )
            lines.append(
                "  chosen="
                + json.dumps(chosen_summary, ensure_ascii=True)
                + " | field_checks="
                + json.dumps(
                    _diagnostic_field_checks(result.field_checks),
                    ensure_ascii=True,
                )
            )
    output = "\n".join(lines) + "\n"
    output_path = (
        Path(__file__).resolve().parents[1]
        / "evaluation"
        / "reference_probe_output.txt"
    )
    output_path.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
