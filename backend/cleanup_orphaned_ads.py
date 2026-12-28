#!/usr/bin/env python3
"""Dry-run-first cleanup for old campaign media not referenced by any campaign."""
from __future__ import annotations

import argparse
import os

import app
from media_validation import cleanup_orphaned_media

DEFAULT_RETENTION_SECONDS = int(os.getenv("JUICED_AD_MEDIA_ORPHAN_RETENTION_SECONDS", str(7 * 24 * 60 * 60)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--older-than-seconds", type=int, default=DEFAULT_RETENTION_SECONDS)
    parser.add_argument("--apply", action="store_true", help="Delete eligible unreferenced media; default is dry-run.")
    args = parser.parse_args()
    if args.older_than_seconds < 0:
        parser.error("--older-than-seconds must be non-negative")

    # Read the authoritative reference set before asking the cleanup routine
    # to take the shared storage lock and evaluate file age.
    with app.db() as connection:
        referenced = {
            row["creative_url"] for row in connection.execute(
                "SELECT creative_url FROM campaigns WHERE creative_url IS NOT NULL"
            )
        }
    candidates = cleanup_orphaned_media(
        app.ROOT / "uploads" / "ads",
        referenced,
        args.older_than_seconds,
        apply=args.apply,
    )
    total_bytes = sum(item["size_bytes"] for item in candidates)
    mode = "APPLIED" if args.apply else "DRY RUN"
    print(f"{mode}: {len(candidates)} orphaned media file(s), {total_bytes} bytes")
    for item in candidates:
        print(f"{item['filename']} {item['size_bytes']} bytes")
    if not args.apply:
        print("No files were deleted. Re-run with --apply only after reviewing this list.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
