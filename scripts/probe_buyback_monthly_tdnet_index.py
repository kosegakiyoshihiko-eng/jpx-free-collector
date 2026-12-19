#!/usr/bin/env python3
"""Fetch only issuer 8766's public Yanoshin TDnet index and exact-match 11 monthly IDs.

Live-probe execution is opt-in via the established CI commit-message gate. JSON2 Tdnet envelopes are unwrapped before matching.

This is a public third-party index probe, not an official TDnet API. Live probe rerun with source-index diagnostics. It outputs
only the 11 matched metadata rows, preserves source flags, and never downloads
PDFs or writes raw 300/1000-row API responses to disk.
"""
import argparse
import csv
import json
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path


def norm_code(value):
    code = str(value or "").strip().upper()
    return code + "0" if len(code) == 4 and code.isdigit() else code


def reconcile(monthly_rows, metadata_rows):
    by_id = defaultdict(list)
    for row in metadata_rows:
        did = str(row.get("id", "") or row.get("disclosure_id", "")).strip()
        if did:
            by_id[did].append(row)

    results = []
    for source in monthly_rows:
        did = str(source.get("source_disclosure_id", "")).strip()
        matches = by_id.get(did, [])
        out = {
            "source_disclosure_id": did,
            "source_program_id": source.get("program_id", ""),
            "canonical_program_key": f'{norm_code(source.get("company_code"))}|{str(source.get("resolution_date",""))[:10]}',
            "company_code": source.get("company_code", ""),
            "reporting_period": source.get("reporting_period", ""),
            "source_reconciliation_required": str(source.get("source_reconciliation_required", "")).lower(),
            "metadata_match_count": len(matches),
            "metadata_source": "Yanoshin public TDnet WEB-API",
            "official_tdnet_timestamp_status": "NOT_OFFICIAL_THIRD_PARTY_PROXY",
        }
        if not did:
            out["status"] = "HOLD_MISSING_SOURCE_ID"
        elif len(matches) == 0:
            out["status"] = "HOLD_ID_NOT_FOUND"
        elif len(matches) > 1:
            out["status"] = "HOLD_DUPLICATE_ID"
        else:
            item = matches[0]
            api_code = item.get("company_code", "")
            if norm_code(source.get("company_code")) != norm_code(api_code):
                out["status"] = "HOLD_COMPANY_CODE_MISMATCH"
            else:
                out.update({
                    "status": "EXACT_ID_AND_ISSUER_MATCH",
                    "publication_datetime": item.get("pubdate", ""),
                    "company_name": item.get("company_name", ""),
                    "title": item.get("title", ""),
                    "document_url": item.get("document_url", ""),
                    "api_company_code": api_code,
                })
        results.append(out)

    statuses = defaultdict(int)
    for row in results:
        statuses[row["status"]] += 1
    source_ids = {str(r.get("source_disclosure_id","")).strip() for r in monthly_rows}
    api_ids = {str(r.get("id", "") or r.get("disclosure_id", "")).strip() for r in metadata_rows}
    api_dates = sorted(str(r.get("pubdate", "") or r.get("publication_datetime", "")).strip()
                       for r in metadata_rows if r.get("pubdate") or r.get("publication_datetime"))
    summary = {
        "monthly_source_rows": len(monthly_rows),
        "unique_source_disclosure_ids": len(source_ids),
        "api_metadata_rows": len(metadata_rows),
        "api_first_item_sample": [{k: r.get(k, "") for k in ("id", "company_code", "pubdate", "title")}
                                  for r in metadata_rows[:5]],
        "api_last_item_sample": [{k: r.get(k, "") for k in ("id", "company_code", "pubdate", "title")}
                                 for r in metadata_rows[-5:]],
        "target_ids_present_in_api": sorted(source_ids & api_ids),
        "target_ids_absent_from_api": sorted(source_ids - api_ids),
        "api_pubdate_min": api_dates[0] if api_dates else "",
        "api_pubdate_max": api_dates[-1] if api_dates else "",
        "api_sample_field_names": sorted(metadata_rows[0].keys()) if metadata_rows else [],
        "exact_id_and_issuer_matches": statuses["EXACT_ID_AND_ISSUER_MATCH"],
        "hold_rows": len(results) - statuses["EXACT_ID_AND_ISSUER_MATCH"],
        "status_counts": dict(statuses),
        "official_timestamp_verified": False,
        "pdf_content_verified": False,
        "program_link_assigned": False,
    }
    return results, summary


def unwrap_items(raw_items):
    """Handle Yanoshin JSON2 responses where each row is wrapped as {Tdnet: {...}}."""
    items = []
    for row in raw_items:
        if isinstance(row, dict) and isinstance(row.get("Tdnet"), dict):
            items.append(row["Tdnet"])
        else:
            items.append(row)
    return items


def fetch_index(code="8766", limit=1000, timeout=30):
    query = urllib.parse.urlencode({"limit": limit})
    url = f"https://webapi.yanoshin.jp/webapi/tdnet/list/{code}.json2?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "IRCS-Buyback-Metadata-Probe/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    raw_items = payload.get("items", [])
    if not isinstance(raw_items, list):
        raise ValueError("Yanoshin response 'items' is not a list")
    items = unwrap_items(raw_items)
    return items, {"url": url, "total_count": payload.get("total_count"), "condition_desc": payload.get("condition_desc", ""),
                   "raw_item_shape": sorted(raw_items[0].keys()) if raw_items and isinstance(raw_items[0], dict) else [],
                   "unwrapped_item_shape": sorted(items[0].keys()) if items and isinstance(items[0], dict) else []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--monthly-ledger", default="data/tokyo_marine_2026_monthly_buyback_actuals_normalized.csv")
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args()
    with Path(args.monthly_ledger).open(encoding="utf-8-sig", newline="") as f:
        monthly = list(csv.DictReader(f))
    metadata, source = fetch_index(limit=args.limit, timeout=args.timeout)
    rows, summary = reconcile(monthly, metadata)
    summary["index_source"] = source
    print(json.dumps({"summary": summary, "matched_rows": rows}, ensure_ascii=False, indent=2))
    if summary["hold_rows"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
