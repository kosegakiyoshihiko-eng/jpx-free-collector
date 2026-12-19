#!/usr/bin/env python3
"""Create and inspect a consistent, read-only SQLite snapshot of the local daily-price catalog.

This script never modifies the source database. It records WAL/SHM sidecar state,
uses SQLite's online Backup API (not a raw file copy), checks integrity, and writes
a table inventory. Run locally where the user's Vault is mounted.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def quote_ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def inspect_db(conn: sqlite3.Connection) -> tuple[dict, list[dict]]:
    integrity_rows = [r[0] for r in conn.execute("PRAGMA integrity_check")]
    quick_rows = [r[0] for r in conn.execute("PRAGMA quick_check")]
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    inventory = []
    for (table_name,) in tables:
        table_q = quote_ident(table_name)
        columns = [dict(cid=r[0], name=r[1], type=r[2], notnull=bool(r[3]), pk=bool(r[5]))
                   for r in conn.execute(f"PRAGMA table_info({table_q})")]
        row_count = conn.execute(f"SELECT COUNT(*) FROM {table_q}").fetchone()[0]
        col_names = [c["name"] for c in columns]
        date_cols = [c for c in col_names if any(k in c.lower() for k in ("date", "day", "datetime", "timestamp"))]
        code_cols = [c for c in col_names if c.lower() in ("code", "symbol", "ticker", "security_code", "local_code")]
        ranges = {}
        for col in date_cols:
            try:
                lo, hi = conn.execute(f"SELECT MIN({quote_ident(col)}), MAX({quote_ident(col)}) FROM {table_q}").fetchone()
                ranges[col] = {"min": lo, "max": hi}
            except sqlite3.DatabaseError as exc:
                ranges[col] = {"error": str(exc)}
        distinct_codes = {}
        for col in code_cols:
            try:
                distinct_codes[col] = conn.execute(
                    f"SELECT COUNT(DISTINCT {quote_ident(col)}) FROM {table_q}"
                ).fetchone()[0]
            except sqlite3.DatabaseError as exc:
                distinct_codes[col] = {"error": str(exc)}
        inventory.append({
            "table": table_name, "rows": row_count, "columns": columns,
            "date_ranges": ranges, "distinct_code_counts": distinct_codes
        })
    summary = {
        "integrity_check": "ok" if integrity_rows == ["ok"] else integrity_rows,
        "quick_check": "ok" if quick_rows == ["ok"] else quick_rows,
        "journal_mode": conn.execute("PRAGMA journal_mode").fetchone()[0],
        "page_count": conn.execute("PRAGMA page_count").fetchone()[0],
        "page_size": conn.execute("PRAGMA page_size").fetchone()[0],
        "user_version": conn.execute("PRAGMA user_version").fetchone()[0],
        "table_count": len(inventory),
        "total_rows": sum(x["rows"] for x in inventory),
    }
    return summary, inventory


def run(source: Path, output_dir: Path) -> dict:
    source = source.expanduser().resolve()
    output_dir = output_dir.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Source database not found: {source}")
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot = output_dir / f"catalog_snapshot_{stamp}.sqlite3"
    if snapshot.exists():
        raise FileExistsError(snapshot)

    sidecars = {}
    for suffix in ("-wal", "-shm"):
        p = Path(str(source) + suffix)
        sidecars[suffix] = {
            "exists": p.exists(), "size_bytes": p.stat().st_size if p.exists() else None,
            "sha256": sha256_file(p)
        }
    source_before = {"size_bytes": source.stat().st_size, "sha256": sha256_file(source)}
    source_uri = source.as_uri() + "?mode=ro"
    src = sqlite3.connect(source_uri, uri=True, timeout=60)
    tmp_fd, tmp_name = tempfile.mkstemp(prefix="catalog_snapshot_", suffix=".sqlite3.tmp", dir=output_dir)
    os.close(tmp_fd)
    tmp = Path(tmp_name)
    try:
        dst = sqlite3.connect(tmp, timeout=60)
        try:
            src.backup(dst, pages=1024, sleep=0.1)
            summary, inventory = inspect_db(dst)
            if summary["integrity_check"] != "ok" or summary["quick_check"] != "ok":
                raise RuntimeError(f"Snapshot integrity failed: {summary}")
            dst.commit()
        finally:
            dst.close()
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        src.close()

    tmp.replace(snapshot)
    source_after = {"size_bytes": source.stat().st_size, "sha256": sha256_file(source)}
    sidecars_after = {}
    for suffix in ("-wal", "-shm"):
        p = Path(str(source) + suffix)
        sidecars_after[suffix] = {
            "exists": p.exists(), "size_bytes": p.stat().st_size if p.exists() else None,
            "sha256": sha256_file(p)
        }
    snap_conn = sqlite3.connect(f"file:{snapshot.as_posix()}?mode=ro", uri=True)
    try:
        summary_after, inventory_after = inspect_db(snap_conn)
    finally:
        snap_conn.close()
    report = {
        "audit_id": f"DAILY-CATALOG-{stamp}",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_path": str(source),
        "source_before": source_before,
        "source_after": source_after,
        "source_changed_during_backup": source_before != source_after,
        "sidecars_before": sidecars,
        "sidecars_after": sidecars_after,
        "sidecars_changed_during_backup": sidecars != sidecars_after,
        "source_state_changed_during_backup": (
            source_before != source_after or sidecars != sidecars_after
        ),
        "snapshot_path": str(snapshot),
        "snapshot_size_bytes": snapshot.stat().st_size,
        "snapshot_sha256": sha256_file(snapshot),
        "snapshot_integrity": summary_after,
        "table_inventory": inventory_after,
        "limitations": [
            "A valid SQLite snapshot does not prove that all rows are economically correct.",
            "Date ranges are inferred from column names and must be reviewed against schema documentation.",
            "This audit does not alter or move the source database or its WAL/SHM files."
        ]
    }
    report_path = output_dir / f"catalog_audit_{stamp}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    inventory_path = output_dir / f"catalog_tables_{stamp}.csv"
    with inventory_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["table", "rows", "columns_json", "date_ranges_json", "distinct_code_counts_json"])
        w.writeheader()
        for row in inventory_after:
            w.writerow({
                "table": row["table"], "rows": row["rows"],
                "columns_json": json.dumps(row["columns"], ensure_ascii=False),
                "date_ranges_json": json.dumps(row["date_ranges"], ensure_ascii=False),
                "distinct_code_counts_json": json.dumps(row["distinct_code_counts"], ensure_ascii=False)
            })
    return {"report": str(report_path), "snapshot": str(snapshot), "inventory": str(inventory_path),
            "integrity": summary_after["integrity_check"], "tables": summary_after["table_count"],
            "total_rows": summary_after["total_rows"], "snapshot_size_bytes": snapshot.stat().st_size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="Path to catalog.sqlite3")
    ap.add_argument("--out-dir", required=True, help="Separate audit output directory")
    args = ap.parse_args()
    print(json.dumps(run(Path(args.db), Path(args.out_dir)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
