#!/usr/bin/env python3
"""Offline, local-only reconciliation of official JPX/J-Quants TDnet index exports
against the third-party Yanoshin metadata history.

No API calls, credentials, PDFs, OHLCV data, or external uploads are performed.
The caller supplies locally exported official JSON/CSV and third-party CSV files.
Exact event matching is conservative: code + date + normalized title. Fuzzy title
matches are diagnostics only and never silently merged.
"""
import argparse
import csv
import difflib
import gzip
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

BUYBACK_TERMS = (
    "自己株式", "自社株", "自己株取得", "自己株式取得", "自己株式の取得",
    "市場買付", "市場買い付け", "ToSTNeT", "トストネット"
)

FIELD_ALIASES = {
    "disc_no": ("DiscNo", "discNo", "disclosure_id", "id"),
    "code": ("Code", "code", "company_code", "security_code"),
    "name": ("Name", "name", "company_name"),
    "date": ("DiscDate", "discDate", "publication_date", "date"),
    "time": ("DiscTime", "discTime", "publication_time", "time"),
    "datetime": ("publication_datetime", "published_at", "datetime"),
    "title": ("Title", "title"),
    "status": ("DiscStatus", "discStatus", "status"),
    "rev_no": ("RevNo", "revNo", "revision_number"),
}

def first_value(row, aliases):
    for key in aliases:
        if key in row and row[key] not in (None, ""):
            return str(row[key]).strip()
    return ""

def norm_code(value):
    return re.sub(r"\s+", "", str(value or "")).upper()

def norm_title(value):
    s = unicodedata.normalize("NFKC", str(value or "")).casefold()
    # Keep letters/numbers only; this removes whitespace and punctuation variants
    # without translating semantically different words.
    return "".join(ch for ch in s if ch.isalnum())

def parse_datetime(date_value, time_value="", datetime_value=""):
    raw = datetime_value.strip()
    if raw:
        raw = raw.replace("T", " ").replace("Z", "")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                    "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
            try:
                return datetime.strptime(raw[:19], fmt), "DATETIME_FIELD"
            except ValueError:
                pass
    d = date_value.strip().replace("/", "-")
    t = time_value.strip()
    if d and t:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                    "%Y-%m-%d %H%M%S", "%Y-%m-%d %H%M"):
            try:
                return datetime.strptime(d + " " + t, fmt), "DATE_TIME_FIELDS"
            except ValueError:
                pass
    if d:
        try:
            return datetime.strptime(d[:10], "%Y-%m-%d"), "DATE_ONLY"
        except ValueError:
            pass
    return None, "UNPARSEABLE"

def load_rows(path):
    p = Path(path)
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            for key in ("data", "results", "items", "records"):
                if isinstance(raw.get(key), list):
                    return raw[key]
            raise ValueError(f"JSON root object has no supported row array: {p}")
        if isinstance(raw, list):
            return raw
        raise ValueError(f"Unsupported JSON root type: {p}")
    opener = gzip.open if p.suffix.lower() == ".gz" else open
    with opener(p, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def canonicalize(row, source):
    if not isinstance(row, dict):
        raise ValueError(f"Expected object row in {source}")
    code = norm_code(first_value(row, FIELD_ALIASES["code"]))
    title = first_value(row, FIELD_ALIASES["title"])
    dt, time_source = parse_datetime(
        first_value(row, FIELD_ALIASES["date"]),
        first_value(row, FIELD_ALIASES["time"]),
        first_value(row, FIELD_ALIASES["datetime"])
    )
    if not code or not title or dt is None:
        return None
    return {
        "source": source,
        "source_id": first_value(row, FIELD_ALIASES["disc_no"]),
        "code": code,
        "name": first_value(row, FIELD_ALIASES["name"]),
        "date": dt.strftime("%Y-%m-%d"),
        "time": dt.strftime("%H:%M:%S") if time_source != "DATE_ONLY" else "",
        "datetime": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "time_source": time_source,
        "title": title,
        "title_norm": norm_title(title),
        "status": first_value(row, FIELD_ALIASES["status"]),
        "rev_no": first_value(row, FIELD_ALIASES["rev_no"]),
        "is_buyback_title": any(norm_title(term) in norm_title(title) for term in BUYBACK_TERMS),
    }

def multimap(rows):
    out = defaultdict(list)
    for row in rows:
        out[(row["code"], row["date"], row["title_norm"])].append(row)
    return out

def reconcile(official_raw, third_raw, output_dir):
    official = [x for x in (canonicalize(r, "OFFICIAL") for r in official_raw) if x]
    third = [x for x in (canonicalize(r, "THIRD_PARTY") for r in third_raw) if x]
    om, tm = multimap(official), multimap(third)

    exact = []
    official_only = []
    third_only = []
    timestamp_diffs = []
    ambiguous = []
    used_third = set()
    used_official = set()

    for key in sorted(set(om) | set(tm)):
        olist, tlist = om.get(key, []), tm.get(key, [])
        # A DiscNo mapping is emitted only for a unique 1:1 exact key.
        # Multiplicity on either side invalidates every candidate pair for this key.
        if len(olist) > 1 or len(tlist) > 1:
            ambiguous.append({
                "code": key[0], "date": key[1], "title_norm": key[2],
                "official_count": len(olist), "third_party_count": len(tlist),
                "official_disc_nos": ";".join(x["source_id"] for x in olist),
                "third_party_ids": ";".join(x["source_id"] for x in tlist),
                "resolution": "MULTIPLICITY_REVIEW_REQUIRED_NO_AUTO_LINK"
            })
            official_only.extend(olist)
            third_only.extend(tlist)
            continue
        if len(olist) == 1 and len(tlist) == 1:
            o, t = olist[0], tlist[0]
            exact.append((o, t))
            used_official.add(id(o)); used_third.add(id(t))
            if o["time"] != t["time"]:
                timestamp_diffs.append({
                    "official_disc_no": o["source_id"], "third_party_id": t["source_id"],
                    "code": o["code"], "date": o["date"], "title": o["title"],
                    "official_time": o["time"], "third_party_time": t["time"],
                    "official_time_source": o["time_source"],
                    "delta_seconds": None if not o["time"] or not t["time"] else int(
                        (datetime.strptime(o["datetime"], "%Y-%m-%d %H:%M:%S") -
                         datetime.strptime(t["datetime"], "%Y-%m-%d %H:%M:%S")).total_seconds()
                    )
                })
        elif olist:
            official_only.extend(olist)
        elif tlist:
            third_only.extend(tlist)

    exact_match_rows = []
    for official_row, third_row in exact:
        exact_match_rows.append({
            "official_disc_no": official_row["source_id"],
            "third_party_id": third_row["source_id"],
            "company_code": official_row["code"],
            "company_name": official_row["name"] or third_row["name"],
            "disc_date": official_row["date"],
            "official_disc_time": official_row["time"],
            "third_party_time": third_row["time"],
            "official_time_source": official_row["time_source"],
            "title": official_row["title"],
            "disc_status": official_row["status"],
            "rev_no": official_row["rev_no"],
            "is_buyback_title": official_row["is_buyback_title"],
            "match_rule": "UNIQUE_EXACT_CODE_DATE_TITLE"
        })

    # Candidate fuzzy matches within the same code/date are diagnostics only.
    third_by_code_date = defaultdict(list)
    for row in third:
        third_by_code_date[(row["code"], row["date"])].append(row)
    fuzzy = []
    for o in official_only:
        candidates = third_by_code_date.get((o["code"], o["date"]), [])
        scored = sorted(
            ((difflib.SequenceMatcher(None, o["title_norm"], t["title_norm"]).ratio(), t)
             for t in candidates),
            key=lambda z: z[0], reverse=True
        )
        if scored and scored[0][0] >= 0.80:
            score, t = scored[0]
            fuzzy.append({
                "official_disc_no": o["source_id"], "third_party_id": t["source_id"],
                "code": o["code"], "date": o["date"], "official_title": o["title"],
                "third_party_title": t["title"], "similarity": round(score, 4),
                "decision": "DIAGNOSTIC_ONLY_NOT_AUTO_MATCHED"
            })

    official_buyback = [x for x in official if x["is_buyback_title"]]
    third_buyback = [x for x in third if x["is_buyback_title"]]
    official_buyback_only = [x for x in official_only if x["is_buyback_title"]]
    third_buyback_only = [x for x in third_only if x["is_buyback_title"]]

    status_counts = Counter(x["status"] or "NEW_OR_NULL" for x in official)
    summary = {
        "status": "LOCAL_OFFLINE_RECONCILIATION_COMPLETE",
        "official_rows_parsed": len(official),
        "third_party_rows_parsed": len(third),
        "official_rows_rejected_missing_code_title_or_date": len(official_raw) - len(official),
        "third_party_rows_rejected_missing_code_title_or_date": len(third_raw) - len(third),
        "exact_match_rows": len(exact),
        "exact_match_mapping_rows": len(exact_match_rows),
        "ambiguous_keys_auto_linked": 0,
        "official_only_rows": len(official_only),
        "third_party_only_rows": len(third_only),
        "exact_match_timestamp_differences": len(timestamp_diffs),
        "ambiguous_multiplicity_keys": len(ambiguous),
        "fuzzy_title_diagnostics": len(fuzzy),
        "official_buyback_title_rows": len(official_buyback),
        "third_party_buyback_title_rows": len(third_buyback),
        "official_buyback_only_rows": len(official_buyback_only),
        "third_party_buyback_only_rows": len(third_buyback_only),
        "official_disc_status_counts": dict(status_counts),
        "official_rows_with_time": sum(bool(x["time"]) for x in official),
        "official_rows_date_only": sum(x["time_source"] == "DATE_ONLY" for x in official),
        "matching_rule": "exact normalized code + date + title multiset; no ID-based match because source ID namespaces differ",
        "fuzzy_rule": "same code/date, SequenceMatcher >= 0.80; diagnostic only, never auto-linked",
        "limitations": [
            "Official index export is required; this script makes no network/API calls.",
            "The official API's DiscDate/DiscTime are publication date/time, not a measured timestamp for when a downstream provider made the row available.",
            "The J-Quants API does not expose its own availability timestamp for each record.",
            "A matching row does not prove third-party index completeness outside the overlapping exported date window.",
            "Same-code/date/title duplicates require manual review; multiplicities are not silently collapsed.",
            "Official revision/delete status must be interpreted separately from a new disclosure event.",
            "No PDFs are downloaded or parsed; no investment or alpha conclusion is produced."
        ]
    }

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tdnet_official_reconciliation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    def write_csv(name, rows):
        with (out / name).open("w", encoding="utf-8-sig", newline="") as f:
            if not rows:
                f.write("")
                return
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)
    write_csv("tdnet_official_exact_matches.csv", exact_match_rows)
    write_csv("tdnet_official_exact_buyback_matches.csv",
              [row for row in exact_match_rows if row["is_buyback_title"]])
    write_csv("tdnet_official_only.csv", official_only)
    write_csv("tdnet_third_party_only.csv", third_only)
    write_csv("tdnet_timestamp_differences.csv", timestamp_diffs)
    write_csv("tdnet_ambiguous_matches.csv", ambiguous)
    write_csv("tdnet_fuzzy_diagnostics.csv", fuzzy)
    write_csv("tdnet_official_buyback_only.csv", official_buyback_only)
    write_csv("tdnet_third_party_buyback_only.csv", third_buyback_only)
    return summary

def main():
    ap = argparse.ArgumentParser(description="Offline official TDnet index reconciliation")
    ap.add_argument("--official-index", required=True, help="Official J-Quants TDnet /td/list or /td/bulk JSON/CSV export")
    ap.add_argument("--third-party-index", required=True, help="Yanoshin all-disclosures CSV export")
    ap.add_argument("--output-dir", required=True, help="Local output directory; do not upload without rights review")
    args = ap.parse_args()
    official = load_rows(args.official_index)
    third = load_rows(args.third_party_index)
    result = reconcile(official, third, args.output_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
