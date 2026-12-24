import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.claim_extraction import extract_claims


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview spaCy claim extraction from a text file or stdin."
    )
    parser.add_argument(
        "file",
        nargs="?",
        type=Path,
        help="UTF-8 text file to preview; reads stdin when omitted",
    )
    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument(
        "--all",
        action="store_const",
        const=True,
        dest="show_all",
        help="show checkworthy and skipped claims (the default)",
    )
    output_group.add_argument(
        "--claims-only",
        action="store_const",
        const=False,
        dest="show_all",
        help="show only checkworthy claims",
    )
    parser.set_defaults(show_all=True)
    args = parser.parse_args()
    text = args.file.read_text(encoding="utf-8", errors="replace") if args.file else sys.stdin.read()
    claims = extract_claims(text)
    checkworthy_count = sum(claim.is_checkworthy for claim in claims)
    skipped_counts: dict[str, int] = {}

    for claim in claims:
        if not claim.is_checkworthy:
            reason = claim.skip_reason or "other"
            skipped_counts[reason] = skipped_counts.get(reason, 0) + 1
        if not args.show_all and not claim.is_checkworthy:
            continue
        label = "checkworthy" if claim.is_checkworthy else "not checkworthy"
        detail = f"{label}; skip_reason={claim.skip_reason or 'none'}"
        print(f"{claim.position}: [{detail}] {claim.claim_text}")
        if claim.context_sentence:
            print(f"   context: {claim.context_sentence}")

    reason_summary = ", ".join(
        f"{reason}={count}" for reason, count in sorted(skipped_counts.items())
    ) or "none"
    print(
        f"Summary: {checkworthy_count} checkworthy, "
        f"{sum(skipped_counts.values())} skipped (by reason: {reason_summary})"
    )


if __name__ == "__main__":
    main()
