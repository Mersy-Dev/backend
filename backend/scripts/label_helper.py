"""Manual network-enabled retrieval labelling helper. Not run by pytest."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_GOLD_PATH = _BACKEND_DIR / "evaluation" / "retrieval_gold.json"
_LABELLED_PATH = _BACKEND_DIR / "evaluation" / "retrieval_gold.labelled.json"
_JUDGEMENTS_PATH = _BACKEND_DIR / "evaluation" / "passage_judgements.json"


def load_gold(path: Path = _GOLD_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_labelled(
    entries: list[dict],
    path: Path = _LABELLED_PATH,
) -> None:
    path.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def apply_labelling(
    entries: Iterable[dict],
    candidates_by_claim: dict[str, list[dict]],
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> list[dict]:
    labelled = []
    for entry in entries:
        claim = entry["claim"]
        candidates = candidates_by_claim.get(claim, [])
        relevant_dois = list(entry.get("relevant_dois") or [])
        if relevant_dois:
            labelled.append(dict(entry))
            continue
        output_fn(claim)
        for index, candidate in enumerate(candidates, start=1):
            output_fn(
                f"{index}. {candidate['title']} ({candidate.get('year') or 'n.d.'}) "
                f"DOI={candidate.get('doi') or '-'} "
                f"origin={candidate.get('origin') or 'unknown'}"
            )
            output_fn(candidate.get("passage", "")[:300])
        answer = input_fn("Numbers, blank to skip, or none: ").strip()
        updated = dict(entry)
        if answer.lower() == "none":
            updated["relevant_dois"] = []
            updated["notes"] = "Manually labelled: no relevant candidate found"
        elif answer:
            selected: list[str] = []
            for token in answer.replace(",", " ").split():
                if token.isdigit():
                    index = int(token)
                    if 1 <= index <= len(candidates):
                        doi = candidates[index - 1].get("doi")
                        if doi and doi not in selected:
                            selected.append(doi)
            updated["relevant_dois"] = selected
            updated["notes"] = "Manually labelled from system candidates"
        labelled.append(updated)
    return labelled


def normalised_title(title: str) -> str:
    import re

    return re.sub(r"\s+", " ", title.casefold().strip())


def work_identity_for_judgement(candidate: dict) -> str:
    doi = candidate.get("doi")
    if isinstance(doi, str) and doi.strip():
        return doi.strip()
    title = candidate.get("title")
    if isinstance(title, str) and title.strip():
        return f"title:{normalised_title(title)}"
    return "title:unknown"


def apply_passage_judgements(
    entries: Iterable[dict],
    candidates_by_claim: dict[str, list[dict]],
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> list[dict]:
    judgements: list[dict] = []
    for entry in entries:
        claim = entry["claim"]
        candidates = candidates_by_claim.get(claim, [])
        for candidate in candidates:
            output_fn(
                f"\nTitle: {candidate['title']} "
                f"({candidate.get('year') or 'n.d.'})"
            )
            output_fn(f"Origin: {candidate.get('origin') or 'unknown'}")
            output_fn(f"Section: {candidate.get('section') or '-'}")
            output_fn(f"System rank: {candidate['system_rank']}")
            output_fn(candidate.get("passage", "")[:600])
            answer = input_fn(
                "[s] supports / [c] contradicts / [r] related / "
                "[u] unrelated / blank skips: "
            ).strip().casefold()
            if answer not in {"s", "c", "r", "u"}:
                continue
            labels = {
                "s": "supports",
                "c": "contradicts",
                "r": "related",
                "u": "unrelated",
            }
            judgements.append(
                {
                    "claim": claim,
                    "work_identity": work_identity_for_judgement(candidate),
                    "passage": candidate.get("passage", "")[:600],
                    "origin": candidate.get("origin") or "unknown",
                    "system_rank": candidate["system_rank"],
                    "label": labels[answer],
                    "judged_by": "human",
                    "date": datetime.now(timezone.utc).date().isoformat(),
                }
            )
    return judgements


def write_passage_judgements(
    entries: list[dict],
    path: Path = _JUDGEMENTS_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def entries_from_text_file(
    path: Path,
    extract_claims: Callable[[str], Iterable[dict]],
) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    claims = extract_claims(text)
    entries: list[dict] = []
    for claim in claims:
        if getattr(claim, "is_checkworthy", True):
            entries.append(
                {
                    "claim": getattr(claim, "claim_text", str(claim)),
                    "relevant_dois": [],
                }
            )
        if len(entries) >= 10:
            break
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--claim")
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Manual passage-level judgements; performs live retrieval.",
    )
    parser.add_argument(
        "--text-file",
        type=Path,
        help="Plain-text file whose checkworthy claims will be judged.",
    )
    args = parser.parse_args(argv)

    entries = load_gold()
    if args.text_file:
        if args.claim:
            raise ValueError("--claim cannot be combined with --text-file")
        if not args.judge:
            raise ValueError("--text-file requires --judge")
        from app.services.claim_extraction import extract_claims

        entries = entries_from_text_file(args.text_file, extract_claims)
    elif args.claim:
        entries = [entry for entry in entries if entry["claim"] == args.claim]

    from app.services.evidence_retrieval import (
        create_default_retrieval_dependencies,
        retrieve_for_claim,
    )

    candidates_by_claim: dict[str, list[dict]] = {}
    if args.judge:
        from app.config import settings

        settings.retrieval_rank_fusion = False
    for entry in entries:
        if entry.get("relevant_dois"):
            if not args.judge:
                continue
        search_fns, embed_fn, enrich_fn = (
            create_default_retrieval_dependencies()
        )
        result = retrieve_for_claim(
            entry["claim"],
            None,
            search_fns=search_fns,
            embed_fn=embed_fn,
            enrich_fn=enrich_fn,
            top_k=8,
        )
        candidates_by_claim[entry["claim"]] = [
            {
                "title": item.record.title,
                "year": item.record.year,
                "doi": item.record.doi,
                "passage": item.passage.text,
                "section": item.passage.section_name,
                "system_rank": item.rank,
                "origin": (
                    "Excerpt from the paper's full text"
                    if item.passage.origin == "full_text"
                    else "From the abstract"
                    if item.passage.origin == "abstract"
                    else "Only the title was available"
                ),
            }
            for item in result.evidence
        ]

    if args.judge:
        if _JUDGEMENTS_PATH.exists() and not args.write:
            print(
                "Existing passage judgements were not overwritten; "
                "rerun with --write to replace them."
            )
            return 0
        judgements = apply_passage_judgements(
            entries,
            candidates_by_claim,
        )
        if args.write:
            write_passage_judgements(judgements)
            print(f"Wrote {len(judgements)} passage judgements to {_JUDGEMENTS_PATH}")
        else:
            print(
                "No labels written. Rerun with --write to save manual judgements "
                "to passage_judgements.json."
            )
        return 0

    labelled = apply_labelling(entries, candidates_by_claim)
    if args.write:
        _GOLD_PATH.write_text(
            json.dumps(labelled, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("Wrote labels to original retrieval_gold.json (--write).")
    else:
        write_labelled(labelled)
        print(f"Wrote draft labels to {_LABELLED_PATH}")
        print("Original retrieval_gold.json was not overwritten.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
