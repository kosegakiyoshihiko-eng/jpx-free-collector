#!/usr/bin/env python3
"""Local-only, rights-gated archive of a user-downloaded J-Quants TDnet bulk snapshot.

This utility makes no API/network calls. It copies the supplied gzip CSV into a
separate local archive and writes a metadata-only manifest. It never uploads,
prints, or embeds disclosure rows. A rights confirmation and permission reference
are mandatory before any archive output is created.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

REQUIRED_COLUMNS = {
    "DiscNo", "Code", "Name", "DiscDate", "DiscTime", "Title",
    "DiscStatus", "RevNo", "DiscItems", "Docs",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_stamp(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("lastUpdated must include a timezone")
    return parsed.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def add_calendar_years(value: date, years: int) -> date:
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        # Feb 29 -> Feb 28 in a non-leap target year.
        return value.replace(year=value.year + years, month=2, day=28)


def inspect_gzip_csv(source: Path) -> dict:
    counts = Counter()
    disc_nos = set()
    duplicate_disc_nos = 0
    min_date = None
    max_date = None
    row_count = 0
    with gzip.open(source, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_COLUMNS - columns)
        if missing:
            raise ValueError(f"Official TDnet bulk CSV missing columns: {missing}")
        for row in reader:
            row_count += 1
            disc_no = (row.get("DiscNo") or "").strip()
            if disc_no:
                if disc_no in disc_nos:
                    duplicate_disc_nos += 1
                disc_nos.add(disc_no)
            status = (row.get("DiscStatus") or "").strip() or "new_or_null"
            counts[status] += 1
            date = (row.get("DiscDate") or "").strip()
            if date:
                min_date = date if min_date is None else min(min_date, date)
                max_date = date if max_date is None else max(max_date, date)
    return {
        "row_count": row_count,
        "unique_disc_no_count": len(disc_nos),
        "duplicate_disc_no_rows": duplicate_disc_nos,
        "disc_status_counts": dict(sorted(counts.items())),
        "min_disc_date": min_date,
        "max_disc_date": max_date,
        "required_columns_present": True,
    }


def archive_snapshot(
    source: Path,
    archive_dir: Path,
    last_updated: str,
    retrieved_at: str,
    permission_reference: str,
    rights_confirmed: bool,
) -> dict:
    if not rights_confirmed:
        raise PermissionError("Rights gate blocked: pass --rights-confirmed yes only after confirming the applicable license.")
    if not permission_reference.strip():
        raise PermissionError("Rights gate blocked: --permission-reference is required.")
    source = source.expanduser().resolve()
    archive_dir = archive_dir.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if source == archive_dir or source in archive_dir.parents:
        raise ValueError("Archive directory cannot be the source file or one of its parent directories.")
    if archive_dir == source.parent or source.parent in archive_dir.parents:
        raise ValueError("Choose an archive directory outside the source file directory.")
    stamp = safe_stamp(last_updated)
    retrieved_dt = datetime.fromisoformat(retrieved_at.replace("Z", "+00:00"))
    if retrieved_dt.tzinfo is None:
        raise ValueError("retrieved_at must include a timezone")
    retrieved_jst_date = retrieved_dt.astimezone(ZoneInfo("Asia/Tokyo")).date()
    retrieved_utc = retrieved_dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    source_hash = sha256_file(source)
    source_size = source.stat().st_size
    data_summary = inspect_gzip_csv(source)

    earliest_expiry = None
    days_until_expiry = None
    retention_priority = "UNKNOWN_NO_DISC_DATE"
    if data_summary["min_disc_date"]:
        oldest_date = date.fromisoformat(data_summary["min_disc_date"])
        earliest_expiry = add_calendar_years(oldest_date, 5)
        days_until_expiry = (earliest_expiry - retrieved_jst_date).days
        if days_until_expiry < 0:
            retention_priority = "EXPIRED_OR_OUTSIDE_WINDOW"
        elif days_until_expiry <= 180:
            retention_priority = "URGENT_WITHIN_180_DAYS"
        else:
            retention_priority = "NORMAL"

    archive_dir.mkdir(parents=True, exist_ok=True)
    stem = f"tdnet_bulk_{stamp}_{source_hash[:16]}"
    archive_file = archive_dir / f"{stem}.csv.gz"
    manifest_file = archive_dir / f"{stem}.manifest.json"
    if archive_file.exists() or manifest_file.exists():
        if archive_file.is_file() and manifest_file.is_file() and sha256_file(archive_file) == source_hash:
            return {
                "status": "ALREADY_ARCHIVED_IDENTICAL_SNAPSHOT",
                "archive_file": str(archive_file),
                "manifest_file": str(manifest_file),
                "sha256": source_hash,
            }
        raise FileExistsError("Archive name collision; existing files were not overwritten.")

    temp_archive = archive_dir / f".{stem}.tmp"
    temp_manifest = archive_dir / f".{stem}.manifest.tmp"
    try:
        shutil.copyfile(source, temp_archive)
        if sha256_file(temp_archive) != source_hash:
            raise RuntimeError("Copied archive SHA-256 mismatch.")
        manifest = {
            "status": "ARCHIVED_LOCAL_TDNET_BULK_SNAPSHOT",
            "source_filename": source.name,
            "archive_filename": archive_file.name,
            "last_updated": last_updated,
            "retrieved_at_utc": retrieved_utc,
            "retention_rule": "J-Quants TDnet index/files are available for five years from disclosure date.",
            "oldest_disclosure_date": data_summary["min_disc_date"],
            "estimated_earliest_retention_expiry_date": earliest_expiry.isoformat() if earliest_expiry else None,
            "estimated_days_until_earliest_expiry_at_retrieval": days_until_expiry,
            "retention_priority": retention_priority,
            "retention_expiry_is_date_estimate": True,
            "source_size_bytes": source_size,
            "archive_size_bytes": temp_archive.stat().st_size,
            "sha256": source_hash,
            "permission_reference": permission_reference.strip(),
            "rights_confirmed_by_operator": True,
            "data_summary": data_summary,
            "limitations": [
                "This is a snapshot of the current five-year TDnet index, not a complete historical revision archive.",
                "Provider-overwritten pre-correction/deletion states cannot be reconstructed from this snapshot.",
                "No vendor availability timestamp is supplied by the provider.",
                "This utility makes no network calls and does not validate the legal scope of the supplied permission reference.",
                "Raw index files and this manifest must remain within the permitted local retention scope.",
            ],
        }
        temp_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_archive.replace(archive_file)
        temp_manifest.replace(manifest_file)
    except Exception:
        temp_archive.unlink(missing_ok=True)
        temp_manifest.unlink(missing_ok=True)
        archive_file.unlink(missing_ok=True)
        raise
    return {
        "status": "ARCHIVED_LOCAL_TDNET_BULK_SNAPSHOT",
        "archive_file": str(archive_file),
        "manifest_file": str(manifest_file),
        "sha256": source_hash,
        "oldest_disclosure_date": data_summary["min_disc_date"],
        "estimated_earliest_retention_expiry_date": earliest_expiry.isoformat() if earliest_expiry else None,
        "estimated_days_until_earliest_expiry_at_retrieval": days_until_expiry,
        "retention_priority": retention_priority,
        "row_count": data_summary["row_count"],
        "duplicate_disc_no_rows": data_summary["duplicate_disc_no_rows"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Rights-gated local archive of a downloaded TDnet bulk CSV snapshot.")
    parser.add_argument("--input-gzip-csv", required=True)
    parser.add_argument("--archive-dir", required=True)
    parser.add_argument("--last-updated", required=True, help="API lastUpdated ISO-8601 timestamp")
    parser.add_argument("--retrieved-at", required=True, help="Local retrieval time, ISO-8601 with timezone")
    parser.add_argument("--permission-reference", required=True, help="Existing license/permission record reference")
    parser.add_argument("--rights-confirmed", choices=["yes"], required=True)
    args = parser.parse_args()
    result = archive_snapshot(
        Path(args.input_gzip_csv),
        Path(args.archive_dir),
        args.last_updated,
        args.retrieved_at,
        args.permission_reference,
        args.rights_confirmed == "yes",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
