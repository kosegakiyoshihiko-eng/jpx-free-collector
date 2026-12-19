"""Compute buyback program execution metrics from a reviewed program registry.

The registry must distinguish confirmed actuals from provisional/unknown values.
This tool does not infer missing actuals and does not combine planned, actual,
cumulative, or cancellation events.
"""
import argparse
import csv
import json
import pathlib
from datetime import date


def _num(value):
    if value is None or str(value).strip() == "":
        return None
    return float(str(value).replace(",", "").strip())


def _months_between(start, end):
    s = date.fromisoformat(str(start)[:10])
    e = date.fromisoformat(str(end)[:10])
    days = (e - s).days
    return max(days / 30.4375, 0.0)


def calculate(row):
    limit_shares = _num(row.get("limit_shares"))
    limit_amount = _num(row.get("limit_amount_yen"))
    actual_shares = _num(row.get("actual_shares"))
    actual_amount = _num(row.get("actual_amount_yen"))
    asof = row.get("actual_asof") or row.get("closure_date") or ""
    start = row.get("period_start") or ""
    source_level = str(row.get("source_level", ""))
    unknown_markers = ("actuals_unverified", "provisional_metadata_link_only")
    source_reconciliation_required = "source_reconciliation_required" in source_level
    shares_verified = bool(actual_shares is not None and "actual_shares_unverified" not in source_level
                           and "provisional_metadata_link_only" not in source_level)
    amount_verified = bool(actual_amount is not None and "actual_amount_unverified" not in source_level
                           and "actuals_unverified" not in source_level
                           and "provisional_metadata_link_only" not in source_level)
    actuals_verified = shares_verified and amount_verified

    out = dict(row)
    out["actuals_verified"] = actuals_verified
    out["source_reconciliation_required"] = source_reconciliation_required
    out["shares_verified"] = shares_verified
    out["amount_verified"] = amount_verified
    out["share_utilization_pct_calc"] = None
    out["amount_utilization_pct_calc"] = None
    out["remaining_shares_calc"] = None
    out["remaining_amount_yen_calc"] = None
    out["elapsed_months"] = None
    out["average_actual_amount_per_month_yen"] = None
    out["average_actual_shares_per_month"] = None
    out["amount_limit_exceeded"] = False
    out["share_limit_exceeded"] = False
    out["metric_review_required"] = True

    if limit_shares is not None and shares_verified:
        out["share_utilization_pct_calc"] = round(actual_shares / limit_shares * 100, 4) if limit_shares else None
        out["remaining_shares_calc"] = limit_shares - actual_shares
        out["share_limit_exceeded"] = actual_shares > limit_shares
    if limit_amount is not None and amount_verified:
        out["amount_utilization_pct_calc"] = round(actual_amount / limit_amount * 100, 4) if limit_amount else None
        out["remaining_amount_yen_calc"] = limit_amount - actual_amount
        out["amount_limit_exceeded"] = actual_amount > limit_amount
    if (shares_verified or amount_verified) and start and asof:
        months = _months_between(start, asof)
        out["elapsed_months"] = round(months, 3)
        if months > 0:
            if amount_verified:
                out["average_actual_amount_per_month_yen"] = round(actual_amount / months, 2)
            if shares_verified:
                out["average_actual_shares_per_month"] = round(actual_shares / months, 2)
        out["metric_review_required"] = bool(not actuals_verified or source_reconciliation_required or out["share_limit_exceeded"] or out["amount_limit_exceeded"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    with pathlib.Path(args.registry).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    results = [calculate(row) for row in rows]
    if results:
        fields = list(dict.fromkeys(k for row in results for k in row))
        with pathlib.Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(results)
    summary = {
        "programs": len(results),
        "actuals_verified": sum(r["actuals_verified"] for r in results),
        "actuals_unverified": sum(not r["actuals_verified"] for r in results),
        "metric_review_required": sum(r["metric_review_required"] for r in results),
        "limit_exceeded": sum(r["amount_limit_exceeded"] or r["share_limit_exceeded"] for r in results),
    }
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
