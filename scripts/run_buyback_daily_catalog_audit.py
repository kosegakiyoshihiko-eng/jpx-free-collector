#!/usr/bin/env python3
"""Run the two existing local-only daily catalog audits against one consistent snapshot.

The source SQLite DB and its WAL/SHM files are opened read-only. A timestamped
snapshot is created by SQLite's Online Backup API in a separate output folder.
The 2,395-code coverage audit then reads that exact snapshot. No OHLCV values
are written to the combined manifest or coverage outputs.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load audit module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(db_path: Path, cohort_csv: Path, output_dir: Path) -> dict:
    db = db_path.expanduser().resolve()
    cohort = cohort_csv.expanduser().resolve()
    out = output_dir.expanduser().resolve()

    if not db.is_file():
        raise FileNotFoundError(f"Source database not found: {db}")
    if not cohort.is_file():
        raise FileNotFoundError(f"Candidate cohort CSV not found: {cohort}")
    if out == db or out in db.parents or db.parent in out.parents:
        raise ValueError(
            "Choose a new audit output directory that neither contains nor is inside "
            "the source database directory."
        )
    if out.exists():
        raise FileExistsError(
            f"Audit output directory already exists; choose a new path to avoid overwriting prior results: {out}"
        )

    out.mkdir(parents=True, exist_ok=False)
    integrity_dir = out / "sqlite_integrity"
    coverage_dir = out / "candidate_coverage"

    integrity_mod = load_script(
        "audit_existing_daily_catalog",
        ROOT / "audit_existing_daily_catalog.py",
    )
    coverage_mod = load_script(
        "audit_buyback_daily_catalog",
        ROOT / "audit_buyback_daily_catalog.py",
    )

    integrity_result = integrity_mod.run(db, integrity_dir)
    integrity_report = json.loads(
        Path(integrity_result["report"]).read_text(encoding="utf-8")
    )
    snapshot = Path(integrity_result["snapshot"]).resolve()
    snapshot_integrity = integrity_report["snapshot_integrity"]
    source_state_changed = bool(
        integrity_report.get("source_state_changed_during_backup", False)
    )

    result = {
        "status": "BLOCKED",
        "source_database": str(db),
        "candidate_cohort_csv": str(cohort),
        "output_directory": str(out),
        "integrity_audit": integrity_result,
        "snapshot_path": str(snapshot),
        "snapshot_sha256": integrity_report.get("snapshot_sha256"),
        "source_state_changed_during_backup": source_state_changed,
        "snapshot_integrity_check": snapshot_integrity.get("integrity_check"),
        "snapshot_quick_check": snapshot_integrity.get("quick_check"),
        "coverage_audit": None,
        "interpretation": [
            "The source DB and WAL/SHM are read-only; the snapshot is a separate local audit copy.",
            "Coverage is measured against the same consistent snapshot that passed SQLite integrity checks.",
            "No OHLCV values are written to the audit outputs.",
            "A successful synthetic test does not establish real database coverage or economic price accuracy.",
        ],
    }

    if (
        snapshot_integrity.get("integrity_check") != "ok"
        or snapshot_integrity.get("quick_check") != "ok"
    ):
        result["status"] = "BLOCKED_SNAPSHOT_INTEGRITY_FAILURE"
    elif source_state_changed:
        result["status"] = "BLOCKED_SOURCE_STATE_CHANGED_DURING_BACKUP"
    else:
        codes = coverage_mod.read_candidate_codes(cohort)
        coverage = coverage_mod.inspect_database(snapshot, codes, coverage_dir)
        result["coverage_audit"] = coverage
        result["candidate_market_data_codes"] = len(codes)
        result["status"] = (
            "READ_ONLY_SNAPSHOT_AND_COVERAGE_AUDIT_COMPLETE"
            if coverage.get("status") == "READ_ONLY_BUYBACK_CATALOG_AUDIT_COMPLETE"
            else "BLOCKED_COVERAGE_AUDIT"
        )

    manifest = out / "buyback_daily_catalog_combined_audit.json"
    manifest.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    result["combined_manifest"] = str(manifest)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run local SQLite integrity and 2,395-code coverage audits on one snapshot."
    )
    parser.add_argument("--db", required=True, help="Existing catalog.sqlite3; read-only")
    parser.add_argument("--cohort-csv", required=True, help="lossless_panel/issuer_cohort.csv")
    parser.add_argument("--output-dir", required=True, help="Separate local audit output directory")
    args = parser.parse_args()
    result = run(Path(args.db), Path(args.cohort_csv), Path(args.output_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "READ_ONLY_SNAPSHOT_AND_COVERAGE_AUDIT_COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())
