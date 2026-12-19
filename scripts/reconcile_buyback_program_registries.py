#!/usr/bin/env python3
"""Audit source-ID aliases across two partial buyback registries.

This is NOT the authoritative 21-program master. It groups the two supplied
source registries by economic key and preserves every source ID.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

NUMERIC_FIELDS = (
    "limit_shares", "limit_amount_yen", "actual_shares", "actual_amount_yen",
    "share_utilization_pct", "amount_utilization_pct",
)
COMPARE_FIELDS = (
    "period_start", "period_end", "actual_asof", "status", *NUMERIC_FIELDS,
)


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalize_code(code):
    code = (code or "").strip().upper()
    # Project convention: append 0 to four-digit issuer codes to align with
    # the five-digit legacy TDnet code; preserve existing five-digit codes.
    if re.fullmatch(r"\d{4}", code):
        return code + "0"
    return code


def as_number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def has_variant(field, values, tolerance=0.01):
    values = [str(v).strip() for v in values if v is not None and str(v).strip()]
    if len(set(values)) <= 1:
        return False
    if field in NUMERIC_FIELDS:
        nums = [as_number(v) for v in values]
        if all(v is not None for v in nums) and max(nums) - min(nums) <= tolerance:
            return False
    return True


def choose_value(field, group):
    vals = [str(r.get(field, "")).strip() for r in group if str(r.get(field, "")).strip()]
    if not vals:
        return ""
    if field in NUMERIC_FIELDS:
        nums = [(as_number(r.get(field)), str(r.get(field, "")).strip()) for r in group]
        nums = [(n, raw) for n, raw in nums if n is not None]
        if nums and max(n for n, _ in nums) - min(n for n, _ in nums) <= 0.01:
            return max(nums, key=lambda x: (len(x[1].split(".")[-1]) if "." in x[1] else 0, len(x[1])))[1]
    return vals[0] if len(set(vals)) == 1 else ""


def audit_aliases(cross_rows, verified_rows):
    all_rows = []
    for source, rows in (("cross_company", cross_rows), ("verified_yoshicon_ia", verified_rows)):
        for row in rows:
            r = dict(row)
            r["_source_registry"] = source
            r["_source_program_id"] = str(row.get("program_id", "")).strip()
            all_rows.append(r)

    groups_by_key = defaultdict(list)
    for row in all_rows:
        code = normalize_code(row.get("company_code", ""))
        date = str(row.get("resolution_date", "")).strip()
        if not code or not date:
            raise ValueError(f"source row missing company_code/resolution_date: {row}")
        row["_economic_key"] = f"{code}|{date}"
        groups_by_key[row["_economic_key"]].append(row)

    groups, aliases, variants = [], [], []
    for economic_key, group in sorted(groups_by_key.items()):
        variant_fields = [field for field in COMPARE_FIELDS
                          if has_variant(field, [r.get(field, "") for r in group])]
        source_ids = sorted({r["_source_program_id"] for r in group if r["_source_program_id"]})
        names = sorted({str(r.get("company_name", "")).strip() for r in group if str(r.get("company_name", "")).strip()})
        source_names = sorted({r["_source_registry"] for r in group})
        needs_review = bool(variant_fields) or any(
            str(r.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
            for r in group
        )
        group_row = {
            "source_economic_key": economic_key,
            "company_code_normalized": economic_key.split("|", 1)[0],
            "resolution_date": economic_key.split("|", 1)[1],
            "company_names": ";".join(names),
            "source_program_ids": ";".join(source_ids),
            "source_registry_names": ";".join(source_names),
            "source_registry_rows": len(group),
            "duplicate_source_rows": len(group) - 1,
            "source_variant_fields": ";".join(variant_fields),
            "source_reconciliation_required": str(needs_review).lower(),
            "review_status": "source_variants_present" if variant_fields else (
                "reconciliation_required" if needs_review else "matched_across_sources"
            ),
        }
        for field in COMPARE_FIELDS:
            group_row[field] = choose_value(field, group)
        groups.append(group_row)

        for row in group:
            aliases.append({
                "source_registry": row["_source_registry"],
                "source_program_id": row["_source_program_id"],
                "source_economic_key": economic_key,
                "company_code_original": row.get("company_code", ""),
                "company_code_normalized": group_row["company_code_normalized"],
                "resolution_date": group_row["resolution_date"],
            })
        if variant_fields:
            variants.append({
                "source_economic_key": economic_key,
                "company_code_normalized": group_row["company_code_normalized"],
                "resolution_date": group_row["resolution_date"],
                "variant_fields": ";".join(variant_fields),
                "source_program_ids": ";".join(source_ids),
                "source_values_json": json.dumps(
                    {field: [r.get(field, "") for r in group] for field in variant_fields},
                    ensure_ascii=False
                ),
            })

    summary = {
        "schema_version": "1.0",
        "source_rows": len(all_rows),
        "source_economic_groups": len(groups),
        "duplicate_source_rows": sum(r["duplicate_source_rows"] for r in groups),
        "groups_with_multiple_source_ids": sum(r["source_registry_rows"] > 1 for r in groups),
        "groups_with_source_variants": len(variants),
        "groups_requiring_review": sum(r["source_reconciliation_required"] == "true" for r in groups),
        "economic_key": "five-digit normalized company_code + resolution_date",
        "normalization_rule": "append 0 to four-digit company codes; preserve existing five-digit codes",
        "scope_note": "This is a source-alias audit for two partial registries; it does not replace the 21-row Google Drive canonical program master.",
    }
    return groups, aliases, variants, summary


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cross-registry", required=True)
    ap.add_argument("--verified-registry", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    groups, aliases, variants, summary = audit_aliases(
        read_csv(args.cross_registry), read_csv(args.verified_registry))
    out = Path(args.output_dir)
    write_csv(out / "source_economic_groups.csv", groups)
    write_csv(out / "source_alias_map.csv", aliases)
    write_csv(out / "source_variants.csv", variants)
    (out / "reconciliation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
