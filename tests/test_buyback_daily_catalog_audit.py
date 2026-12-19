import csv
import hashlib
import importlib.util
import json
import sqlite3
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "daily_audit", "scripts/audit_buyback_daily_catalog.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    db = root / "catalog.sqlite3"
    cohort = root / "issuer_cohort.csv"
    out = root / "audit"
    conn = sqlite3.connect(db)
    conn.execute("""
        CREATE TABLE daily_bars(
            code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE bars_by_instrument(
            instrument_id INTEGER, trade_date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE instrument_master(
            instrument_id INTEGER, code TEXT, effective_from TEXT, effective_to TEXT
        )
    """)
    conn.execute("INSERT INTO bars_by_instrument VALUES(1,'2022-01-04',1,2,0.5,1.5,100)")
    conn.execute("INSERT INTO instrument_master VALUES(1,'89000','2020-01-01','')")
    conn.executemany(
        "INSERT INTO daily_bars VALUES(?,?,?,?,?,?,?)",
        [
            ("1234.T", "2022-01-04", 987654.321, 987655, 987653, 987654, 100),
            ("1234.T", "2022-01-05", 987654.321, 987656, 987652, 987655, 200),
            ("56780", "2022-01-04", 888888.888, 888889, 888887, 888888, 300),
            ("5678.T", "2022-01-05", 888888.888, 888890, 888886, 888889, 400),
        ],
    )
    conn.commit()
    conn.close()

    with cohort.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["company_code", "market_data_codes"])
        w.writeheader()
        w.writerows([
            {"company_code": "1234", "market_data_codes": "12340"},
            {"company_code": "5678", "market_data_codes": "56780"},
            {"company_code": "8900", "market_data_codes": "89000"},
        ])

    before = hashlib.sha256(db.read_bytes()).hexdigest()
    codes = mod.read_candidate_codes(cohort)
    result = mod.inspect_database(db, codes, out)
    after = hashlib.sha256(db.read_bytes()).hexdigest()
    assert before == after, "source SQLite database was modified"
    assert result["status"] == "READ_ONLY_BUYBACK_CATALOG_AUDIT_COMPLETE"
    assert result["candidate_market_data_codes"] == 3
    assert result["candidate_codes_with_direct_price_data"] == 2
    assert result["candidate_codes_without_direct_price_data_or_unresolved"] == 1

    with (out / "buyback_daily_catalog_per_code.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = {r["market_data_code"]: r for r in csv.DictReader(f)}
    assert rows["12340"]["status"] == "MATCHED_SINGLE_DIRECT_SERIES"
    assert rows["12340"]["stored_code_aliases"] == "1234.T"
    assert rows["12340"]["first_date"] == "2022-01-04"
    assert rows["12340"]["last_date"] == "2022-01-05"
    assert rows["56780"]["status"] == "MULTIPLE_TABLES_OR_STORED_ALIASES_REVIEW"
    assert rows["89000"]["status"] == "NO_DIRECT_PRICE_DATA_OR_INTERNAL_ID_JOIN_REQUIRED"

    schema = json.loads((out / "buyback_daily_catalog_schema.json").read_text(encoding="utf-8"))
    join_candidates = schema["potential_internal_id_master_join_pairs"]
    assert any(
        x["daily_table"] == "bars_by_instrument"
        and x["master_table"] == "instrument_master"
        and x["daily_identifier_column"] == "instrument_id"
        for x in join_candidates
    )
    assert all(x["decision"] == "SCHEMA_CANDIDATE_ONLY_REQUIRES_EFFECTIVE_DATE_AND_UNIQUENESS_AUDIT" for x in join_candidates)

    # Metadata output must not disclose price values.
    for output in out.iterdir():
        if output.is_file():
            raw = output.read_text(encoding="utf-8-sig")
            assert "987654.321" not in raw
            assert "888888.888" not in raw

    # A 4/5-digit alias collision is flagged, never silently merged.
    ambiguous_db = root / "ambiguous.sqlite3"
    conn = sqlite3.connect(ambiguous_db)
    conn.execute("CREATE TABLE daily_bars(code TEXT, date TEXT, close REAL)")
    conn.execute("INSERT INTO daily_bars VALUES('1234.T','2022-01-04',123456.789)")
    conn.commit()
    conn.close()
    ambiguous_csv = root / "ambiguous_cohort.csv"
    with ambiguous_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["market_data_codes"])
        w.writeheader()
        w.writerows([{"market_data_codes": "12340"}, {"market_data_codes": "1234"}])
    amb = mod.inspect_database(ambiguous_db, mod.read_candidate_codes(ambiguous_csv), root / "ambiguous_out")
    with (root / "ambiguous_out" / "buyback_daily_catalog_per_code.csv").open(encoding="utf-8-sig", newline="") as f:
        amb_rows = list(csv.DictReader(f))
    assert all(r["status"] == "AMBIGUOUS_CODE_ALIAS_REVIEW" for r in amb_rows)
    assert amb["candidate_codes_with_ambiguous_aliases"] == 2

    # Missing DB is blocked and does not create output artifacts.
    missing = mod.inspect_database(root / "missing.sqlite3", ["99990"], root / "missing_out")
    assert missing["status"] == "BLOCKED_DB_NOT_FOUND"
    assert not (root / "missing_out").exists()


    # Null/blank dates must not be counted as duplicate code-date keys.
    null_db = root / "null_dates.sqlite3"
    conn = sqlite3.connect(null_db)
    conn.execute("CREATE TABLE daily_bars(code TEXT, date TEXT, open REAL, close REAL)")
    conn.executemany(
        "INSERT INTO daily_bars VALUES(?,?,?,?)",
        [
            ("1234.T", "2022-01-04", 10, 11),
            ("1234.T", "2022-01-04", 10, 11),
            ("1234.T", None, 10, 11),
            ("1234.T", "", 10, 11),
        ],
    )
    conn.commit()
    conn.close()
    null_cohort = root / "null_dates_cohort.csv"
    with null_cohort.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["market_data_codes"])
        w.writeheader()
        w.writerow({"market_data_codes": "12340"})
    mod.inspect_database(null_db, mod.read_candidate_codes(null_cohort), root / "null_dates_out")
    null_schema = json.loads(
        (root / "null_dates_out" / "buyback_daily_catalog_schema.json").read_text(encoding="utf-8")
    )
    null_stats = null_schema["direct_code_date_pairs"][0]["stored_series_metadata"]["1234.T"]
    assert null_stats["row_count"] == 4
    assert null_stats["distinct_dates"] == 1
    assert null_stats["null_or_blank_date_rows"] == 2
    assert null_stats["duplicate_rows_same_code_date"] == 1

print("PASS: read-only catalog audit, 5-digit aliases, missing series, multiple series, collision hold, no price-value output")
