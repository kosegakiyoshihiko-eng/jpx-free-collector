"""Build point-in-time buyback disclosure panels from the full TDnet metadata universe.

Outputs:
  - issuer_cohort.csv: one row per normalized issuer code
  - event_panel.csv: one row per disclosure, available no earlier than publication timestamp
  - issuer_month_panel.csv: cumulative disclosure-event counts by issuer and month

Important: title classification is a screening label only. No buyback amount/share
is inferred from titles. The panel is not a confirmed execution dataset and is not
a return backtest.
"""
import argparse
import calendar
import csv
import pathlib
import re
from collections import defaultdict, Counter

EVENT_TYPES = (
    "resolution_candidate", "monthly_status_candidate", "tostnet_announcement",
    "tostnet_result", "correction", "cancellation", "treasury_share_disposal",
    "preferred_share_redemption", "tender_offer_or_application",
    "other_buyback_related_review", "other_self_share_related",
)


def normalize_code(value):
    code = str(value or "").strip()
    # TDnet metadata commonly carries the 5-character code with trailing 0.
    # Do not strip/alter alphabetic new codes.
    if len(code) == 5 and code.endswith("0") and code[:4].isdigit():
        return code[:4]
    return code


def classify_title(title):
    t = title or ""
    if "訂正" in t:
        return "correction"
    if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式", t) and ("取得条項" in t or "金銭対価" in t):
        return "preferred_share_redemption"
    if any(x in t for x in ("社員持株会", "譲渡制限付株式", "株式報酬", "第三者割当による自己株式の処分")):
        return "treasury_share_disposal"
    if "ToSTNeT" in t or "ＴｏＳＴＮｅＴ" in t:
        return "tostnet_result" if "結果" in t else "tostnet_announcement"
    if "公開買付" in t:
        return "tender_offer_or_application"
    if ("取得に係る事項の決定" in t or "取得に関する事項の決定" in t or "取得枠" in t) and any(x in t for x in ("取得", "買付")):
        return "resolution_candidate"
    if any(x in t for x in ("市場買付", "市場買い付け", "取得状況", "取得結果", "取得終了", "取得完了", "取得状況（途中経過）")):
        return "monthly_status_candidate"
    if "消却" in t:
        return "cancellation"
    if "取得" in t or "買付" in t:
        return "other_buyback_related_review"
    return "other_self_share_related"


def build_panels(input_csv, cohort_csv, event_csv, monthly_csv, min_status=2):
    issuer = defaultdict(lambda: {
        "names": Counter(), "disclosure_count": 0, "resolution_count": 0,
        "monthly_count": 0, "tostnet_count": 0, "first_date": "", "last_date": "",
        "rows": []
    })
    with pathlib.Path(input_csv).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("title", "") or ""
            if "自己株式" not in title and "自社株" not in title:
                continue
            code = normalize_code(row.get("company_code", ""))
            if not code:
                continue
            g = issuer[code]
            g["names"][row.get("company_name", "")] += 1
            g["disclosure_count"] += 1
            et = classify_title(title)
            if et == "resolution_candidate":
                g["resolution_count"] += 1
            elif et == "monthly_status_candidate":
                g["monthly_count"] += 1
            elif et in ("tostnet_announcement", "tostnet_result"):
                g["tostnet_count"] += 1
            dt = row.get("publication_datetime", "")
            if dt and (not g["first_date"] or dt < g["first_date"]):
                g["first_date"] = dt
            if dt and (not g["last_date"] or dt > g["last_date"]):
                g["last_date"] = dt
            g["rows"].append((row, et, code))

    cohort = []
    selected_codes = set()
    for code, g in issuer.items():
        is_candidate = g["resolution_count"] >= 1 and (g["monthly_count"] >= min_status or g["tostnet_count"] >= 2)
        if not is_candidate:
            continue
        selected_codes.add(code)
        cohort.append({
            "company_code": code,
            "company_name": g["names"].most_common(1)[0][0],
            "disclosure_count": g["disclosure_count"],
            "resolution_count": g["resolution_count"],
            "monthly_status_count": g["monthly_count"],
            "tostnet_count": g["tostnet_count"],
            "first_date": g["first_date"],
            "last_date": g["last_date"],
            "cohort_rule": f"resolution>=1 AND (monthly_status>={min_status} OR ToSTNeT>=2)",
            "classification_status": "title_metadata_screen_only_not_pdf_verified"
        })
    cohort.sort(key=lambda r: (-r["monthly_status_count"], -r["tostnet_count"], -r["resolution_count"], -r["disclosure_count"], r["company_code"]))

    events = []
    seen_ids = Counter()
    for code in selected_codes:
        for row, et, normalized in issuer[code]["rows"]:
            seen_ids[row.get("id", "")] += 1
            events.append({
                "disclosure_id": row.get("id", ""),
                "publication_datetime": row.get("publication_datetime", ""),
                "availability_timestamp": row.get("publication_datetime", ""),
                "event_date": (row.get("publication_datetime", "")[:10]),
                "event_month": (row.get("publication_datetime", "")[:7]),
                "company_code": normalized,
                "company_name": row.get("company_name", ""),
                "title": row.get("title", ""),
                "event_type": et,
                "document_url": row.get("document_url", ""),
                "source_asof_rule": "Usable only at/after publication_datetime",
                "classification_status": "title_metadata_screen_only_not_pdf_verified"
            })
    events.sort(key=lambda r: (r["company_code"], r["publication_datetime"], r["disclosure_id"]))
    for row in events:
        row["duplicate_disclosure_id"] = seen_ids[row["disclosure_id"]] > 1

    monthly_counts = defaultdict(Counter)
    names = {}
    for row in events:
        key = (row["company_code"], row["event_month"])
        monthly_counts[key][row["event_type"]] += 1
        names[row["company_code"]] = row["company_name"]
    monthly = []
    running = defaultdict(Counter)
    for code, month in sorted(monthly_counts):
        running[code].update(monthly_counts[(code, month)])
        year, mon = map(int, month.split("-"))
        month_end = calendar.monthrange(year, mon)[1]
        rec = {"company_code": code, "company_name": names[code], "event_month": month,
               "availability_timestamp": f"{year:04d}-{mon:02d}-{month_end:02d} 23:59:59"}
        for et in EVENT_TYPES:
            rec[et + "_monthly"] = monthly_counts[(code, month)][et]
            rec[et + "_cumulative"] = running[code][et]
        monthly.append(rec)

    def write(path, rows):
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = list(rows[0]) if rows else []
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            if fields:
                w.writeheader()
                w.writerows(rows)

    write(cohort_csv, cohort)
    write(event_csv, events)
    write(monthly_csv, monthly)
    return {
        "candidate_issuers": len(cohort),
        "event_rows": len(events),
        "issuer_month_rows": len(monthly),
        "unique_disclosure_ids": len({r["disclosure_id"] for r in events}),
        "duplicate_disclosure_ids": sum(1 for r in events if r["duplicate_disclosure_id"]),
        "precision_recall_status": "not_estimated_title_screen_only",
        "actual_execution_amounts_inferred": 0
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--cohort", required=True)
    ap.add_argument("--events", required=True)
    ap.add_argument("--monthly", required=True)
    ap.add_argument("--min-status", type=int, default=2)
    args = ap.parse_args()
    import json
    print(json.dumps(build_panels(args.input, args.cohort, args.events, args.monthly, args.min_status), ensure_ascii=False))
