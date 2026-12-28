#!/usr/bin/env python3
"""Preview or explicitly remove old campaign media not referenced by any campaign.

Default behavior is dry-run. Deletion requires the explicit --apply flag.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from app import ROOT, db
from media_validation import cleanup_orphaned_media


def positive_hours(value: str) -> int:
    hours = int(value)
    if hours < 1:
        raise argparse.ArgumentTypeError("retention hours must be at least 1")
    return hours


def campaign_creative_urls() -> set[str]:
    with db() as connection:
        rows = connection.execute(
            "SELECT creative_url FROM campaigns WHERE creative_url IS NOT NULL"
        ).fetchall()
    return {str(row["creative_url"]) for row in rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--older-than-hours",
        type=positive_hours,
        default=positive_hours(os.getenv("JUICED_ORPHAN_MEDIA_RETENTION_HOURS", "72")),
        help="minimum age for an unreferenced upload (default: 72 hours)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="delete the listed unreferenced files; without this flag only preview",
    )
    args = parser.parse_args()

    folder = ROOT / "uploads" / "ads"
    records = cleanup_orphaned_media(
        folder,
        campaign_creative_urls,
        older_than_seconds=args.older_than_hours * 3600,
        apply=args.apply,
    )
    print(json.dumps({
        "mode": "apply" if args.apply else "dry-run",
        "retention_hours": args.older_than_hours,
        "candidate_count": len(records),
        "files": records,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
