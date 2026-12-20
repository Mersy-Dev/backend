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
    args = parser.parse_args()
    text = args.file.read_text(encoding="utf-8", errors="replace") if args.file else sys.stdin.read()

    for claim in extract_claims(text):
        label = "checkworthy" if claim.is_checkworthy else "not checkworthy"
        detail = f"{label}; skip_reason={claim.skip_reason or 'none'}"
        print(f"{claim.position}: [{detail}] {claim.claim_text}")
        if claim.context_sentence:
            print(f"   context: {claim.context_sentence}")


if __name__ == "__main__":
    main()
