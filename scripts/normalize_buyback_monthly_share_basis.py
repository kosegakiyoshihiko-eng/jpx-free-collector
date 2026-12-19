"""Normalize monthly buyback share counts to a consistent post-split basis.

Preserves reported figures and appends normalized fields. Does not silently
resolve conflicting sources. Each row retains its source_reconciliation_required flag.
"""
import argparse
import csv
import json
import pathlib
from collections import defaultdict


def normalize_row(row):
    ratio = int(float(row.get("split_ratio") or 1))
    basis = row.get("share_basis", "")
    monthly = int(float(row.get("monthly_shares") or 0))
    cumulative = int(float(row.get("cumulative_shares") or 0))
    multiplier = ratio if basis == "pre_split" else 1
    out = dict(row)
    out["monthly_shares_post_split_basis"] = monthly * multiplier
    out["cumulative_shares_post_split_basis"] = cumulative * multiplier
    out["average_monthly_purchase_price_yen"] = (
        round(float(row.get("monthly_amount_yen") or 0) /
              out["monthly_shares_post_split_basis"], 2)
        if out["monthly_shares_post_split_basis"] else ""
    )
    out["normalization_method"] = "multiply_by_split_ratio" if multiplier > 1 else "unchanged"
    out["source_reconciliation_required"] = (
        "True" if "reconciliation required" in row.get("verification", "").lower()
        or "differs" in row.get("verification", "").lower()
        else "False"
    )
    return out


def normalize(rows):
    result = [normalize_row(r) for r in rows]
    sums = defaultdict(lambda: {"shares": 0, "amount": 0})
    for r in result:
        p = r.get("program_id", "")
        sums[p]["shares"] += int(r["monthly_shares_post_split_basis"])
        sums[p]["amount"] += int(float(r.get("monthly_amount_yen") or 0))
    for r in result:
        s = sums[r.get("program_id", "")]
        r["program_monthly_sum_shares_post_split_basis"] = s["shares"]
        r["program_monthly_sum_amount_yen"] = s["amount"]
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    with pathlib.Path(args.input).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    result = normalize(rows)
    if result:
        fields = list(dict.fromkeys(k for r in result for k in r))
        with pathlib.Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(result)
    summary = {}
    for r in result:
        summary[r["program_id"]] = {
            "monthly_sum_shares_post_split_basis": r["program_monthly_sum_shares_post_split_basis"],
            "monthly_sum_amount_yen": r["program_monthly_sum_amount_yen"],
            "source_reconciliation_required": any(
                x["source_reconciliation_required"] == "True"
                for x in result if x["program_id"] == r["program_id"]
            )
        }
    print(json.dumps({"rows": len(result), "programs": summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()
