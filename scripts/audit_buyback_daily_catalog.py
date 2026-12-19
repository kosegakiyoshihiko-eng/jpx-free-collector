#!/usr/bin/env python3
"""Read-only local audit of buyback-candidate coverage in the existing SQLite daily catalog.

This script is intended to run on the user's local PC against the existing catalog.sqlite3.
It emits metadata only (codes, row counts, date ranges, schema and coverage statuses).
It never prints OHLCV values, modifies the database, checkpoints WAL, or downloads data.
"""
import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

CODE_COLS = {
    "code", "symbol", "ticker", "ticker_code", "security_code", "issue_code",
    "instrument_code", "provider_symbol", "source_symbol", "local_code",
    "stock_code", "sec_code", "provider_code", "ticker_symbol"
}
DATE_COLS = {
    "date", "trade_date", "trading_date", "session_date", "price_date",
    "bar_date", "datetime", "timestamp", "time", "traded_on", "trade_dt",
    "trade_day", "date_jst"
}
PRICE_COLS = {
    "open", "high", "low", "close", "adj_close", "adjusted_close",
    "adj_open", "adj_high", "adj_low", "volume", "vol", "turnover",
    "value", "trading_value"
}
META_HINTS = (
    "source", "provider", "vendor", "adjust", "split", "dividend", "currency",
    "exchange", "market", "unit", "quality", "status", "observed", "retrieved",
    "available", "asof", "hash", "sha", "version", "raw"
)
IDENTIFIER_COLS = {
    "instrument_id", "series_id", "security_id", "asset_id", "listing_id",
    "instrument_key", "series_key", "security_key", "ticker_id", "symbol_id",
    "provider_instrument_id", "provider_series_id"
}

def norm_name(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")

def norm_code(value):
    return re.sub(r"\s+", "", str(value or "")).upper()

def quote_ident(value):
    return '"' + str(value).replace('"', '""') + '"'

def code_aliases(value):
    """Return plausible storage aliases without silently choosing between them."""
    raw = norm_code(value)
    bases = {raw}
    if raw.endswith(".T"):
        bases.add(raw[:-2])
    # Japanese cash-equity data commonly alternates between the project five-digit
    # legacy key and the four-character exchange code. Keep both as aliases.
    for base in list(bases):
        if len(base) == 5 and base.endswith("0"):
            bases.add(base[:-1])
        elif len(base) == 4 and base.isdigit():
            bases.add(base + "0")
    out = set()
    for base in bases:
        if not base:
            continue
        out.update({base, base + ".T", "TSE:" + base, "TSE:" + base + ".T"})
    return out

def read_candidate_codes(path):
    codes = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            values = row.get("market_data_codes") or row.get("market_data_code") or ""
            if not values:
                values = row.get("company_code") or ""
            for value in str(values).split(";"):
                value = norm_code(value)
                if value:
                    codes.add(value)
    if not codes:
        raise ValueError("No market_data_codes/company_code values found in cohort CSV")
    return sorted(codes)

def chunks(values, size):
    for i in range(0, len(values), size):
        yield values[i:i + size]

def inspect_database(db_path, candidate_codes, output_dir, max_tables=5000, alias_chunk_size=400):
    db = Path(db_path)
    if not db.exists():
        return {
            "status": "BLOCKED_DB_NOT_FOUND",
            "db_path": str(db),
            "message": "Database not found. No file was created or modified."
        }
    uri = "file:" + str(db.resolve()).replace("\\", "/") + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    conn.execute("PRAGMA query_only = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        if len(tables) > max_tables:
            raise RuntimeError(f"Too many tables ({len(tables)}); refusing to scan.")

        schema = []
        pairs = []
        for (table,) in tables:
            cols = conn.execute(f"PRAGMA table_info({quote_ident(table)})").fetchall()
            names = [c[1] for c in cols]
            nmap = {norm_name(n): n for n in names}
            code_cols = [nmap[k] for k in nmap if k in CODE_COLS]
            date_cols = [nmap[k] for k in nmap if k in DATE_COLS]
            identifier_cols = [nmap[k] for k in nmap if k in IDENTIFIER_COLS]
            price_cols = [n for n in names if norm_name(n) in PRICE_COLS]
            meta_cols = [n for n in names if any(h in norm_name(n) for h in META_HINTS)]
            schema.append({
                "table": table,
                "columns": names,
                "candidate_code_columns": code_cols,
                "candidate_date_columns": date_cols,
                "candidate_identifier_columns": identifier_cols,
                "price_columns": price_cols,
                "metadata_like_columns": meta_cols
            })
            for cc in code_cols:
                for dc in date_cols:
                    pairs.append((table, cc, dc, price_cols))

        # Discover possible internal-ID -> code master joins from schema only.
        # No join is executed automatically because effective-date semantics vary.
        daily_schemas = [x for x in schema if x["candidate_date_columns"] and x["price_columns"]]
        master_schemas = [x for x in schema if x["candidate_code_columns"]]
        identifier_join_candidates = []
        for daily in daily_schemas:
            for master in master_schemas:
                shared_ids = sorted(set(daily["candidate_identifier_columns"]) &
                                    set(master["candidate_identifier_columns"]))
                for daily_id in shared_ids:
                    identifier_join_candidates.append({
                        "daily_table": daily["table"],
                        "daily_identifier_column": daily_id,
                        "daily_date_columns": daily["candidate_date_columns"],
                        "master_table": master["table"],
                        "master_identifier_column": daily_id,
                        "master_code_columns": master["candidate_code_columns"],
                        "decision": "SCHEMA_CANDIDATE_ONLY_REQUIRES_EFFECTIVE_DATE_AND_UNIQUENESS_AUDIT"
                    })

        aliases_by_code = {code: code_aliases(code) for code in candidate_codes}
        alias_to_codes = defaultdict(set)
        for code, aliases in aliases_by_code.items():
            for alias in aliases:
                alias_to_codes[alias].add(code)

        # Query only candidate aliases, in bounded chunks, and aggregate metadata.
        table_results = []
        code_table_matches = defaultdict(list)
        for table, code_col, date_col, price_cols in pairs:
            t, c, d = quote_ident(table), quote_ident(code_col), quote_ident(date_col)
            found = {}
            all_aliases = sorted(alias_to_codes)
            for alias_chunk in chunks(all_aliases, alias_chunk_size):
                placeholders = ",".join("?" for _ in alias_chunk)
                sql = f"""
                    SELECT CAST({c} AS TEXT) AS stored_code,
                           COUNT(*) AS row_count,
                           COUNT(DISTINCT CASE
                               WHEN {d} IS NOT NULL AND TRIM(CAST({d} AS TEXT)) <> ''
                               THEN CAST({d} AS TEXT) END) AS distinct_dates,
                           COUNT(DISTINCT CASE
                               WHEN {d} IS NOT NULL AND TRIM(CAST({d} AS TEXT)) <> ''
                               THEN CAST({c} AS TEXT) || '|' || CAST({d} AS TEXT) END) AS distinct_code_date_pairs,
                           SUM(CASE
                               WHEN {d} IS NULL OR TRIM(CAST({d} AS TEXT)) = ''
                               THEN 1 ELSE 0 END) AS null_or_blank_date_rows,
                           MIN(CAST({d} AS TEXT)) AS first_date,
                           MAX(CAST({d} AS TEXT)) AS last_date
                    FROM {t}
                    WHERE UPPER(REPLACE(CAST({c} AS TEXT), ' ', '')) IN ({placeholders})
                    GROUP BY CAST({c} AS TEXT)
                """
                for row in conn.execute(sql, [x.upper() for x in alias_chunk]).fetchall():
                    stored = norm_code(row[0])
                    if not stored:
                        continue
                    found[stored] = {
                        "stored_code": stored,
                        "row_count": row[1],
                        "distinct_dates": row[2],
                        "distinct_code_date_pairs": row[3],
                        "null_or_blank_date_rows": row[4] or 0,
                        "duplicate_rows_same_code_date": row[1] - (row[4] or 0) - row[3],
                        "first_date": row[5],
                        "last_date": row[6]
                    }
            matched_codes = defaultdict(list)
            ambiguous = []
            for stored, stats in found.items():
                targets = alias_to_codes.get(stored, set())
                if len(targets) > 1:
                    ambiguous.append({"stored_code": stored, "candidate_codes": sorted(targets)})
                elif len(targets) == 1:
                    matched_codes[next(iter(targets))].append(stats)
            table_record = {
                "table": table,
                "code_column": code_col,
                "date_column": date_col,
                "price_columns": price_cols,
                "is_price_table_candidate": bool(price_cols),
                "matched_candidate_codes": len(matched_codes),
                "matched_stored_series": sum(len(v) for v in matched_codes.values()),
                "ambiguous_stored_aliases": ambiguous,
                "stored_series_metadata": found
            }
            table_results.append(table_record)
            if price_cols:
                for code, matches in matched_codes.items():
                    code_table_matches[code].append({
                        "table": table,
                        "code_column": code_col,
                        "date_column": date_col,
                        "series": matches
                    })

        per_code = []
        for code in candidate_codes:
            matches = code_table_matches.get(code, [])
            stored = sorted({s["stored_code"] for m in matches for s in m["series"]})
            dates = [s["first_date"] for m in matches for s in m["series"] if s["first_date"]]
            ends = [s["last_date"] for m in matches for s in m["series"] if s["last_date"]]
            ambiguous_for_code = any(
                code in item["candidate_codes"]
                for m in table_results for item in m["ambiguous_stored_aliases"]
            )
            if ambiguous_for_code:
                status = "AMBIGUOUS_CODE_ALIAS_REVIEW"
            elif not matches:
                status = "NO_DIRECT_PRICE_DATA_OR_INTERNAL_ID_JOIN_REQUIRED"
            elif len(matches) > 1 or len(stored) > 1:
                status = "MULTIPLE_TABLES_OR_STORED_ALIASES_REVIEW"
            else:
                status = "MATCHED_SINGLE_DIRECT_SERIES"
            per_code.append({
                "market_data_code": code,
                "status": status,
                "matched_table_count": len(matches),
                "stored_code_aliases": ";".join(stored),
                "first_date": min(dates) if dates else "",
                "last_date": max(ends) if ends else "",
                "series_row_counts_not_deduplicated": sum(s["row_count"] for m in matches for s in m["series"]),
                "distinct_date_counts_not_deduplicated": sum(s["distinct_dates"] for m in matches for s in m["series"])
            })

        price_tables = [x for x in table_results if x["is_price_table_candidate"]]
        matched = sum(x["status"] in ("MATCHED_SINGLE_DIRECT_SERIES", "MULTIPLE_TABLES_OR_STORED_ALIASES_REVIEW") for x in per_code)
        summary = {
            "status": "READ_ONLY_BUYBACK_CATALOG_AUDIT_COMPLETE",
            "database": {
                "db_path": str(db),
                "db_size_bytes": db.stat().st_size,
                "wal_exists": Path(str(db) + "-wal").exists(),
                "shm_exists": Path(str(db) + "-shm").exists(),
                "audited_at_local": datetime.now().astimezone().isoformat(timespec="seconds")
            },
            "table_count": len(tables),
            "candidate_market_data_codes": len(candidate_codes),
            "tables_with_direct_code_date_pairs": len(pairs),
            "price_table_candidates": len(price_tables),
            "candidate_codes_with_direct_price_data": matched,
            "candidate_codes_without_direct_price_data_or_unresolved": len(candidate_codes) - matched,
            "candidate_codes_with_ambiguous_aliases": sum(x["status"] == "AMBIGUOUS_CODE_ALIAS_REVIEW" for x in per_code),
            "candidate_codes_with_multiple_series_or_tables": sum(x["status"] == "MULTIPLE_TABLES_OR_STORED_ALIASES_REVIEW" for x in per_code),
            "potential_internal_id_master_join_pairs": len(identifier_join_candidates),
            "interpretation_limits": [
                "No OHLCV price values were read into output or printed.",
                "The database was opened with mode=ro and PRAGMA query_only=ON; no schema, row, index, WAL checkpoint, or database file was modified.",
                "A missing direct code/date match does not prove the security is absent; the database may store internal instrument IDs requiring a master-table join.",
                "Multiple stored aliases/tables are not merged automatically.",
                "This is a metadata coverage audit, not price accuracy, corporate-action, listing-history, data-rights, or point-in-time validation.",
                "No missing series is classified as delisted, suspended, zero-volume, or a data error without separate evidence."
            ]
        }
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "buyback_daily_catalog_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out / "buyback_daily_catalog_schema.json").write_text(
            json.dumps({
                "tables": schema,
                "direct_code_date_pairs": table_results,
                "potential_internal_id_master_join_pairs": identifier_join_candidates
            }, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        with (out / "buyback_daily_catalog_per_code.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(per_code[0]))
            writer.writeheader()
            writer.writerows(per_code)
        return summary
    finally:
        conn.close()

def main():
    ap = argparse.ArgumentParser(description="Read-only metadata-only coverage audit of buyback market-data codes")
    ap.add_argument("--db", required=True, help="Explicit path to the existing local catalog.sqlite3; opened read-only")
    ap.add_argument("--cohort-csv", required=True, help="issuer_cohort.csv from the clean full-universe PIT artifact")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--max-tables", type=int, default=5000)
    ap.add_argument("--alias-chunk-size", type=int, default=400)
    args = ap.parse_args()
    codes = read_candidate_codes(args.cohort_csv)
    result = inspect_database(args.db, codes, args.output_dir, args.max_tables, args.alias_chunk_size)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "READ_ONLY_BUYBACK_CATALOG_AUDIT_COMPLETE" else 2

if __name__ == "__main__":
    sys.exit(main())
