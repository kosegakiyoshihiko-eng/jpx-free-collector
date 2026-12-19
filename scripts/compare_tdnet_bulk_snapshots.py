#!/usr/bin/env python3
"""Local-only, fail-closed comparison of two archived TDnet bulk index snapshots.

This utility does not call APIs or upload data. It compares gzip CSV snapshots
using DiscNo as the key, records changed field names and full old/new metadata
rows locally, and never interprets absence from a rolling five-year snapshot
as a deletion. Duplicate DiscNo keys block the comparison.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REQUIRED = {
    "DiscNo", "Code", "Name", "DiscDate", "DiscTime", "Title",
    "DiscStatus", "RevNo", "DiscItems", "Docs",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_snapshot(path: Path) -> tuple[dict, dict]:
    rows = {}
    status_counts = Counter()
    duplicate = []
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = sorted(REQUIRED - set(reader.fieldnames or []))
        if missing:
            raise ValueError(f"Missing required TDnet columns: {missing}")
        for line_no, row in enumerate(reader, start=2):
            disc_no = (row.get("DiscNo") or "").strip()
            if not disc_no:
                raise ValueError(f"Blank DiscNo at CSV line {line_no}")
            if disc_no in rows:
                duplicate.append(disc_no)
            else:
                rows[disc_no] = row
            status_counts[(row.get("DiscStatus") or "").strip() or "new_or_null"] += 1
    if duplicate:
        counts = Counter(duplicate)
        raise ValueError(f"Duplicate DiscNo keys block comparison: {dict(counts)}")
    return rows, dict(sorted(status_counts.items()))


def parse_iso(value: str, label: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"{label} must include a timezone")
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def compare_snapshots(
    older_path: Path,
    newer_path: Path,
    older_last_updated: str,
    newer_last_updated: str,
    output_dir: Path,
) -> dict:
    older_path = older_path.expanduser().resolve()
    newer_path = newer_path.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    if not older_path.is_file() or not newer_path.is_file():
        raise FileNotFoundError("Both archived gzip CSV snapshots must exist.")
    if older_path == newer_path:
        raise ValueError("Older and newer snapshot paths must differ.")
    if output_dir == older_path.parent or output_dir in older_path.parents:
        raise ValueError("Choose a separate output directory, not the older snapshot directory or its parent.")
    if output_dir == newer_path.parent or output_dir in newer_path.parents:
        raise ValueError("Choose a separate output directory, not the newer snapshot directory or its parent.")

    old_time = parse_iso(older_last_updated, "older_last_updated")
    new_time = parse_iso(newer_last_updated, "newer_last_updated")
    if new_time <= old_time:
        raise ValueError("newer_last_updated must be later than older_last_updated.")

    old_rows, old_status = load_snapshot(older_path)
    new_rows, new_status = load_snapshot(newer_path)
    old_keys, new_keys = set(old_rows), set(new_rows)
    added_ids = sorted(new_keys - old_keys)
    absent_ids = sorted(old_keys - new_keys)
    common_ids = sorted(old_keys & new_keys)

    changed = []
    unchanged_count = 0
    for disc_no in common_ids:
        old, new = old_rows[disc_no], new_rows[disc_no]
        changed_fields = sorted(
            key for key in sorted(set(old) | set(new))
            if (old.get(key) or "") != (new.get(key) or "")
        )
        if changed_fields:
            changed.append({
                "DiscNo": disc_no,
                "changed_fields": changed_fields,
                "old_row": old,
                "new_row": new,
                "change_class": (
                    "SAME_DISCNO_REVISION_OR_INDEX_CHANGE"
                    if new.get("DiscStatus") == "revision"
                    else "SAME_DISCNO_DELETE_STATUS"
                    if new.get("DiscStatus") == "delete"
                    else "SAME_DISCNO_METADATA_CHANGE"
                ),
            })
        else:
            unchanged_count += 1

    summary = {
        "status": "LOCAL_TDNET_SNAPSHOT_COMPARISON_COMPLETE",
        "older_last_updated": older_last_updated,
        "newer_last_updated": newer_last_updated,
        "older_snapshot_filename": older_path.name,
        "newer_snapshot_filename": newer_path.name,
        "older_sha256": sha256_file(older_path),
        "newer_sha256": sha256_file(newer_path),
        "older_row_count": len(old_rows),
        "newer_row_count": len(new_rows),
        "added_disc_no_count": len(added_ids),
        "same_disc_no_changed_count": len(changed),
        "unchanged_disc_no_count": unchanged_count,
        "not_in_newer_snapshot_count": len(absent_ids),
        "older_disc_status_counts": old_status,
        "newer_disc_status_counts": new_status,
        "interpretation_limits": [
            "A new DiscNo is a new index record; it is not automatically linked to an older disclosure.",
            "A same-DiscNo change records only the difference between these two acquired snapshots, not the provider's complete revision history.",
            "A row absent from the newer five-year rolling snapshot is NOT classified as deleted; it may have aged out, been omitted, or reflect a data correction.",
            "Only an explicit current DiscStatus=delete is reported as a deletion status.",
            "DiscDate/DiscTime are official TDnet publication time, not J-Quants vendor availability time.",
            "This utility performs no network/API calls and writes local metadata rows only.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "tdnet_snapshot_diff_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output_dir / "tdnet_snapshot_diff_rows.json").write_text(
        json.dumps({
            "added_rows": [new_rows[x] for x in added_ids],
            "same_discno_changed_rows": changed,
            "not_in_newer_snapshot_discnos": absent_ids,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two locally archived TDnet bulk snapshots.")
    parser.add_argument("--older-snapshot", required=True)
    parser.add_argument("--newer-snapshot", required=True)
    parser.add_argument("--older-last-updated", required=True)
    parser.add_argument("--newer-last-updated", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    result = compare_snapshots(
        Path(args.older_snapshot), Path(args.newer_snapshot),
        args.older_last_updated, args.newer_last_updated, Path(args.output_dir)
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
