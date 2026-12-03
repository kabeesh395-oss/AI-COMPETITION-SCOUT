from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from .models import VALID_CLASSIFICATIONS
from .report import write_reports
from .scanner import collect


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="AI Competition Scout CLI")
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip fetching individual official rule pages after platform discovery.",
    )
    parser.add_argument(
        "--max-verify",
        type=int,
        default=85,
        help="Maximum number of official competition pages to fetch during verification (default: 85).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional directory for latest.md and latest.json reports.",
    )
    args = parser.parse_args(argv)

    items = collect(verify_official=not args.no_verify, max_verify=args.max_verify)
    md, js = write_reports(items, out_dir=args.out_dir)
    counts = Counter(item.classification for item in items)
    print(f"Found {len(items)} unique candidate opportunities.")
    for label in VALID_CLASSIFICATIONS:
        print(f"  - {label}: {counts.get(label, 0)}")
    print(f"Markdown report: {md}")
    print(f"JSON report: {js}")


if __name__ == "__main__":
    main()
