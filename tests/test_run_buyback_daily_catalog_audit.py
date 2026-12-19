import csv
import hashlib
import importlib.util
import json
import sqlite3
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "combined_audit", "scripts/run_buyback_daily_catalog_audit.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    source_dir = root / "source"
    source_dir.mkdir()
    db = source_dir / "catalog.sqlite3"
    cohort = root / "issuer_cohort.csv"
    out = root / "audit_output"

    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE daily_bars(code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER)"
    )
    conn.executemany(
        "INSERT INTO daily_bars VALUES(?,?,?,?,?,?,?)",
        [
            ("1234.T", "2022-01-04", 10, 12, 9, 11, 100),
            ("1234.T", "2022-01-05", 11, 13, 10, 12, 200),
        ],
    )
    conn.execute(
        "CREATE TABLE instrument_master(instrument_id INTEGER, code TEXT, effective_from TEXT, effective_to TEXT)"
    )
    conn.execute("INSERT INTO instrument_master VALUES(1,'56780','2020-01-01','')")
    conn.commit()
    conn.close()

    with cohort.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["company_code", "market_data_codes"])
        writer.writeheader()
        writer.writerows([
            {"company_code": "1234", "market_data_codes": "12340"},
            {"company_code": "5678", "market_data_codes": "56780"},
        ])

    before = hashlib.sha256(db.read_bytes()).hexdigest()
    result = mod.run(db, cohort, out)
    after = hashlib.sha256(db.read_bytes()).hexdigest()

    assert before == after
    assert result["status"] == "READ_ONLY_SNAPSHOT_AND_COVERAGE_AUDIT_COMPLETE"
    assert result["snapshot_integrity_check"] == "ok"
    assert result["snapshot_quick_check"] == "ok"
    assert result["source_state_changed_during_backup"] is False
    assert result["candidate_market_data_codes"] == 2
    assert result["coverage_audit"]["candidate_codes_with_direct_price_data"] == 1
    assert Path(result["combined_manifest"]).is_file()

    manifest = json.loads(Path(result["combined_manifest"]).read_text(encoding="utf-8"))
    assert manifest["snapshot_path"] == result["snapshot_path"]
    assert manifest["coverage_audit"]["candidate_codes_without_direct_price_data_or_unresolved"] == 1

    # Re-running into an existing output directory must fail before overwriting
    # any prior report, snapshot or CSV.
    manifest_path = Path(result["combined_manifest"])
    manifest_before = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    try:
        mod.run(db, cohort, out)
    except FileExistsError as exc:
        assert "already exists" in str(exc)
    else:
        raise AssertionError("existing audit output directory must fail closed")
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == manifest_before

    # An output directory that contains the source database is also prohibited.
    try:
        mod.run(db, cohort, root)
    except ValueError as exc:
        assert "neither contains nor is inside" in str(exc)
    else:
        raise AssertionError("source-containing output directory must fail closed")

    # Output must not contain raw OHLCV values from the source database.
    for path in out.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".json", ".csv"}:
            raw = path.read_text(encoding="utf-8-sig")
            assert "10.0" not in raw
            assert '"open": 10' not in raw

    # Output under the source database directory is rejected before writing.
    try:
        mod.run(db, cohort, source_dir / "bad_output")
    except ValueError as exc:
        assert "neither contains nor is inside" in str(exc)
    else:
        raise AssertionError("unsafe output directory was not rejected")

print("PASS: combined read-only snapshot/integrity/2,395-code coverage orchestration")
