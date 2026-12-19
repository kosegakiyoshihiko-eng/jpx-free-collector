"""Build a completed-month, point-in-time disclosure-count panel.

Input is the full disclosure event CSV. This produces counts only; it does not
claim that a title-screened event is a confirmed buyback or that actual yen
execution amounts are known. The current incomplete month is excluded.
"""
import argparse
import calendar
import csv
import pathlib
from collections import defaultdict
from datetime import datetime


def build_panel(rows, cutoff_date):
    cutoff = datetime.fromisoformat(cutoff_date)
    monthly = defaultdict(lambda: defaultdict(int))
    companies = {}
    for row in rows:
        published = datetime.strptime(row["publication_datetime"], "%Y-%m-%d %H:%M:%S")
        if published > cutoff:
            continue
        month = published.strftime("%Y-%m")
        # Do not publish a calendar-month aggregate until that month has ended.
        month_end = datetime(cutoff.year, cutoff.month, calendar.monthrange(cutoff.year, cutoff.month)[1], 23, 59, 59)
        if published.year == cutoff.year and published.month == cutoff.month and cutoff < month_end:
            continue
        code = row["company_code"]
        companies[code] = row.get("company_name", "")
        event_type = row.get("event_type", "unclassified")
        monthly[(code, month)][event_type] += 1

    event_types = sorted({event_type for _, _ in monthly for event_type in monthly[(_, _) ]}) if False else sorted(
        {event_type for counts in monthly.values() for event_type in counts}
    )
    keys = sorted(monthly)
    cumulative = defaultdict(lambda: defaultdict(int))
    out = []
    for code, month in keys:
        counts = monthly[(code, month)]
        row = {"company_code": code, "company_name": companies[code], "event_month": month}
        for event_type in event_types:
            cumulative[code][event_type] += counts.get(event_type, 0)
            row[event_type + "_cum_count"] = cumulative[code][event_type]
            row[event_type + "_month_count"] = counts.get(event_type, 0)
        row["available_at"] = month + "-" + str(calendar.monthrange(int(month[:4]), int(month[5:7]))[1]) + " 23:59:59"
        row["data_scope"] = "disclosure_title_counts_only_not_confirmed_execution_amounts"
        row["lookahead_policy"] = "usable only after available_at"
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--cutoff", required=True, help="ISO timestamp, e.g. 2026-12-19T23:59:59")
    args = ap.parse_args()
    with pathlib.Path(args.input).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    result = build_panel(rows, args.cutoff)
    if result:
        fields = list(dict.fromkeys(k for r in result for k in r))
        with pathlib.Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(result)
    print({"input_events": len(rows), "output_rows": len(result),
           "companies": len({r["company_code"] for r in result}),
           "max_month": max((r["event_month"] for r in result), default=None)})


if __name__ == "__main__":
    main()
