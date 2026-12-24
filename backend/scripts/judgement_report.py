from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Iterable


_BACKEND_DIR = Path(__file__).resolve().parents[1]
_DEFAULT_PATH = _BACKEND_DIR / "evaluation" / "passage_judgements.json"


def load_judgements(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def summarize_judgements(entries: Iterable[dict]) -> dict:
    rows = list(entries)
    counts = Counter(
        row.get("label")
        for row in rows
        if row.get("label") in {"supports", "contradicts", "related", "unrelated"}
    )
    by_claim: dict[str, list[dict]] = {}
    for row in rows:
        claim = str(row.get("claim") or "")
        by_claim.setdefault(claim, []).append(row)

    def hit_stats(claim_rows: list[dict]) -> dict[str, bool]:
        positive_rows = [
            row
            for row in claim_rows
            if row.get("label") in {"supports", "contradicts"}
        ]
        stats: dict[str, bool] = {}
        for top_k in (1, 3, 5):
            stats[f"top_{top_k}"] = any(
                type(row.get("system_rank")) is int
                and 1 <= row["system_rank"] <= top_k
                for row in positive_rows
            )
        return stats

    return {
        "counts": dict(counts),
        "overall": hit_stats(rows),
        "claims": {
            claim: {
                "counts": dict(
                    Counter(
                        row.get("label")
                        for row in claim_rows
                        if row.get("label")
                        in {"supports", "contradicts", "related", "unrelated"}
                    )
                ),
                **hit_stats(claim_rows),
            }
            for claim, claim_rows in by_claim.items()
        },
    }


def print_report(summary: dict) -> None:
    for claim, data in summary["claims"].items():
        print(
            f"{claim} | top1={str(data['top_1']).lower()} "
            f"top3={str(data['top_3']).lower()} "
            f"top5={str(data['top_5']).lower()} "
            f"counts={json.dumps(data['counts'], sort_keys=True)}"
        )
    overall = summary["overall"]
    print(
        f"Overall | top1={str(overall['top_1']).lower()} "
        f"top3={str(overall['top_3']).lower()} "
        f"top5={str(overall['top_5']).lower()} "
        f"counts={json.dumps(summary['counts'], sort_keys=True)}"
    )
    print(
        "Tuning observation on a small hand-labelled set; "
        "not an accuracy result."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=_DEFAULT_PATH)
    args = parser.parse_args(argv)
    print_report(summarize_judgements(load_judgements(args.file)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
