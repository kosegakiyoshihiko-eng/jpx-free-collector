#!/usr/bin/env python3
"""Reconcile duplicate program identifiers across legacy buyback registries.

A canonical program is keyed by normalized issuer code + resolution date.
Original IDs and source rows are preserved; disagreements are emitted rather
than silently overwritten.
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


def normalize_code(code, known_codes):
    code = (code or "").strip().upper()
    # A five-digit TDnet code ending in 0 is normalized only when the matching
    # four-digit issuer code is actually present in the combined source set.
    if re.fullmatch(r"\d{5}", code) and code.endswith("0") and code[:-1] in known_codes:
        return code[:-1]
    return code


def as_number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def compare_values(field, values, tolerance=0.01):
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
            # Prefer the most precise source representation; never average values.
            return max(nums, key=lambda x: (len(x[1].split(".")[-1]) if "." in x[1] else 0, len(x[1])))[1]
    return vals[0] if len(set(vals)) == 1 else ""


def reconcile(cross_rows, verified_rows):
    all_rows = []
    for source, rows in (("cross_company", cross_rows), ("verified_yoshicon_ia", verified_rows)):
        for row in rows:
            r = dict(row)
            r["_source_registry"] = source
            r["_source_program_id"] = str(row.get("program_id", "")).strip()
            all_rows.append(r)

    known_codes = {str(r.get("company_code", "")).strip().upper() for r in all_rows}
    groups = defaultdict(list)
    for row in all_rows:
        code = normalize_code(row.get("company_code", ""), known_codes)
        date = str(row.get("resolution_date", "")).strip()
        if not code or not date:
            raise ValueError(f"program row missing company_code/resolution_date: {row}")
        row["_normalized_code"] = code
        row["_canonical_id"] = f"BBP-{code}-{date.replace('-', '')}"
        groups[(code, date)].append(row)

    programs, aliases, conflicts = [], [], []
    for (code, resolution_date), group in sorted(groups.items()):
        canonical_id = group[0]["_canonical_id"]
        conflict_fields = [field for field in COMPARE_FIELDS
                           if compare_values(field, [r.get(field, "") for r in group])]
        source_ids = sorted({r["_source_program_id"] for r in group if r["_source_program_id"]})
        names = sorted({str(r.get("company_name", "")).strip() for r in group if str(r.get("company_name", "")).strip()})
        source_names = sorted({r["_source_registry"] for r in group})
        needs_review = bool(conflict_fields) or any(
            str(r.get("source_reconciliation_required", "")).strip().lower() in {"true", "1", "yes"}
            for r in group
        )
        program = {
            "canonical_program_id": canonical_id,
            "company_code": code,
            "company_name": max(names, key=len) if names else "",
            "company_name_aliases": ";".join(names),
            "resolution_date": resolution_date,
            "source_program_ids": ";".join(source_ids),
            "source_registry_names": ";".join(source_names),
            "source_registry_rows": len(group),
            "duplicate_source_rows": len(group) - 1,
            "source_conflict_fields": ";".join(conflict_fields),
            "source_reconciliation_required": str(needs_review).lower(),
            "canonical_status": "source_conflict_review" if conflict_fields else (
                "reconciliation_required" if needs_review else "reconciled"
            ),
        }
        for field in COMPARE_FIELDS:
            program[field] = choose_value(field, group)
        programs.append(program)

        for row in group:
            aliases.append({
                "source_registry": row["_source_registry"],
                "source_program_id": row["_source_program_id"],
                "canonical_program_id": canonical_id,
                "company_code_original": row.get("company_code", ""),
                "company_code_normalized": code,
                "resolution_date": resolution_date,
            })
        if conflict_fields:
            conflicts.append({
                "canonical_program_id": canonical_id,
                "company_code": code,
                "resolution_date": resolution_date,
                "conflict_fields": ";".join(conflict_fields),
                "source_program_ids": ";".join(source_ids),
                "source_values_json": json.dumps(
                    {field: [r.get(field, "") for r in group] for field in conflict_fields},
                    ensure_ascii=False
                ),
            })

    summary = {
        "schema_version": "1.0",
        "source_rows": len(all_rows),
        "canonical_programs": len(programs),
        "duplicate_source_rows": sum(p["duplicate_source_rows"] for p in programs),
        "programs_with_multiple_source_ids": sum(p["source_registry_rows"] > 1 for p in programs),
        "programs_with_source_conflicts": len(conflicts),
        "programs_requiring_reconciliation": sum(p["source_reconciliation_required"] == "true" for p in programs),
        "canonical_key": "normalized_company_code + resolution_date",
        "normalization_rule": "strip final 0 from five-digit code only when matching four-digit code exists in source set",
    }
    return programs, aliases, conflicts, summary


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cross-registry", required=True)
    ap.add_argument("--verified-registry", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    programs, aliases, conflicts, summary = reconcile(
        read_csv(args.cross_registry), read_csv(args.verified_registry))
    out = Path(args.output_dir)
    write_csv(out / "canonical_programs.csv", programs)
    write_csv(out / "program_alias_map.csv", aliases)
    write_csv(out / "program_source_conflicts.csv", conflicts)
    (out / "reconciliation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
