#!/usr/bin/env python3
"""Enrich monthly buyback source-ledger rows from the existing TDnet metadata index.

Exact disclosure-ID matching only. The script restores missing publication time,
title and issuer name from the third-party TDnet index, while preserving the
original monthly source ledger and every uncertainty flag. It does not infer a
program link, verify PDF contents, or treat third-party timestamps as official
TDnet time.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def norm_code(value):
    code = str(value or "").strip().upper()
    return code + "0" if len(code) == 4 and code.isdigit() else code


def first(row, names):
    for name in names:
        value = row.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def metadata_id(row):
    return first(row, ("id", "disclosure_id", "DiscNo", "disc_no"))


def enrich(monthly_rows, metadata_rows):
    by_id = defaultdict(list)
    for row in metadata_rows:
        did = metadata_id(row)
        if did:
            by_id[did].append(row)

    output = []
    counts = defaultdict(int)
    for source in monthly_rows:
        row = dict(source)
        source_id = first(source, ("source_disclosure_id", "disclosure_id", "id", "DiscNo"))
        source_code = first(source, ("company_code", "Code", "code"))
        source_program_id = first(source, ("source_program_id", "program_id", "input_program_id"))
        if source_program_id and not row.get("source_program_id"):
            row["source_program_id"] = source_program_id
        matches = by_id.get(source_id, []) if source_id else []

        row["metadata_enrichment_source"] = "third_party_TDnet_full_history_index"
        row["metadata_timestamp_semantics"] = "third_party_index_publication_datetime_proxy_not_official_TDnet_timestamp"
        row["metadata_source_disclosure_id"] = source_id
        row["metadata_match_count"] = len(matches)

        # A canonical key may be derived only from source-ledger issuer code
        # and source-ledger resolution date; the downstream registry must still
        # confirm that exact key exists. Never derive it from title/date heuristics.
        source_resolution_date = first(source, ("resolution_date", "board_resolution_date"))
        existing_key = first(source, ("canonical_program_key",))
        if existing_key:
            expected_key = f"{norm_code(source_code)}|{source_resolution_date[:10]}" if source_code and source_resolution_date else ""
            if expected_key and existing_key != expected_key:
                row["canonical_program_key_validation"] = "HOLD_SOURCE_KEY_MISMATCH"
            else:
                row["canonical_program_key_validation"] = "SOURCE_KEY_PRESERVED"
        elif source_code and source_resolution_date:
            row["canonical_program_key"] = f"{norm_code(source_code)}|{source_resolution_date[:10]}"
            row["canonical_program_key_validation"] = "DERIVED_FROM_EXPLICIT_SOURCE_CODE_AND_RESOLUTION_DATE"
        else:
            row["canonical_program_key_validation"] = "HOLD_MISSING_SOURCE_CODE_OR_RESOLUTION_DATE"

        if not source_id:
            status = "HOLD_MISSING_SOURCE_DISCLOSURE_ID"
            match = None
        elif len(matches) == 0:
            status = "HOLD_DISCLOSURE_ID_NOT_FOUND_IN_INDEX"
            match = None
        elif len(matches) > 1:
            status = "HOLD_DUPLICATE_DISCLOSURE_ID_IN_INDEX"
            match = None
        else:
            match = matches[0]
            meta_code = first(match, ("company_code", "Code", "code"))
            if source_code and meta_code and norm_code(source_code) != norm_code(meta_code):
                status = "HOLD_COMPANY_CODE_MISMATCH"
                match = None
            else:
                status = "EXACT_ID_MATCH"

        if match:
            fields = {
                "publication_datetime": first(match, ("publication_datetime", "published_at", "datetime")),
                "company_name": first(match, ("company_name", "Name", "name")),
                "title": first(match, ("title", "Title")),
                "document_url": first(match, ("document_url", "url", "DocURL")),
            }
            conflicts = []
            for field, value in fields.items():
                existing = str(row.get(field, "") or "").strip()
                if existing and value and existing != value:
                    conflicts.append(field)
                elif not existing and value:
                    row[field] = value
            if conflicts:
                status = "HOLD_EXISTING_METADATA_CONFLICT:" + ";".join(conflicts)
            else:
                row["metadata_index_company_code"] = first(match, ("company_code", "Code", "code"))
                row["metadata_index_id"] = metadata_id(match)
                row["metadata_index_title"] = fields["title"]
                row["metadata_index_publication_datetime"] = fields["publication_datetime"]
                row["event_type"] = row.get("event_type") or "monthly_status_candidate"
                row["disclosure_id"] = source_id
                row["metadata_fields_filled"] = ";".join(
                    field for field in ("publication_datetime", "company_name", "title", "document_url")
                    if not str(source.get(field, "") or "").strip() and fields[field]
                )
                row["event_time_source"] = "third_party_TDnet_index"
                row["event_time_official_verification"] = "NOT_VERIFIED"
        row["metadata_enrichment_status"] = status
        counts[status.split(":")[0]] += 1
        output.append(row)

    summary = {
        "schema_version": "1.0",
        "monthly_source_rows": len(monthly_rows),
        "metadata_index_rows": len(metadata_rows),
        "unique_metadata_disclosure_ids": len(by_id),
        "duplicate_metadata_disclosure_id_groups": sum(len(v) > 1 for v in by_id.values()),
        "enrichment_status_counts": dict(counts),
        "exact_id_only": True,
        "company_code_rule": "normalize 4-digit issuer codes by appending 0; do not fuzzy match",
        "timestamp_boundary": "third-party publication_datetime is a proxy; official TDnet DiscDate/DiscTime is not established by this script",
        "program_link_boundary": "no program_id is assigned; downstream linker must resolve canonical_program_key against a canonical registry",
        "source_flags_preserved": [
            "source_reconciliation_required", "continuity_status_v3",
            "reporting_period", "canonical_program_key", "resolved_canonical_program_id"
        ],
    }
    return output, summary


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--monthly-ledger", required=True)
    ap.add_argument("--metadata-index", required=True)
    ap.add_argument("--output-csv", required=True)
    ap.add_argument("--output-json", required=True)
    ap.add_argument("--summary-json", required=True)
    args = ap.parse_args()
    rows, summary = enrich(read_csv(args.monthly_ledger), read_csv(args.metadata_index))
    write_csv(args.output_csv, rows)
    Path(args.output_json).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    Path(args.summary_json).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
