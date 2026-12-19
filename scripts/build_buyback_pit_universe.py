"""Build a point-in-time buyback research universe from TDnet disclosure metadata.

Title screening only; does not confirm a real buyback. Eligibility is calculated
sequentially at each publication timestamp. Future trigger fields are not
backfilled into earlier event/month snapshots.
"""
import argparse
import calendar
import csv
import json
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

# Keep the PIT-universe screen aligned with the upstream candidate collector and
# the lossless event-panel builder. A title screen is only a candidate gate;
# it must not silently discard alternate issuer wording such as "自己株取得".
CANDIDATE_KEYWORDS = (
    "自己株式の取得", "自己株式取得", "自社株買い", "自己株式立会外買付",
    "ToSTNeT-3", "ToSTNeT－3", "自己株式の公開買付け", "自己株式の取得状況",
    "自己株式の市場買付", "立会市場における取引による自己株式の買付け",
    "自己株式の買付状況", "自己株式の買付けに関する",
    "自己株式（普通株式）の取得状況", "自己株式（普通株式）取得",
    "自己株式の市場買い付け", "自己株式に取得状況", "自己株式 の取得状況",
    "自己株式の立会外買付取引", "自己株取得に係る事項",
    "自己株式の消却および取得枠設定", "自己株式に係る取得",
)

def is_candidate_title(title):
    t = title or ""
    return ("自己株式" in t or "自社株" in t
            or any(keyword.casefold() in t.casefold() for keyword in CANDIDATE_KEYWORDS))

def normalize_code(value):
    code = str(value or "").strip().upper()
    if len(code) == 5 and code.endswith("0") and code[:4].isdigit():
        return code[:4]
    return code

def market_data_code(value):
    code = str(value or "").strip().upper()
    if len(code) == 4 and code.isdigit():
        return code + "0"
    return code

def classify(title):
    t = title or ""
    if "訂正" in t: return "correction"
    if ("優先株式" in t or "優先株" in t) and ("取得条項" in t or "金銭対価" in t): return "preferred_share_redemption"
    if any(x in t for x in ("社員持株会", "譲渡制限付株式", "株式報酬", "第三者割当による自己株式の処分")): return "treasury_share_disposal"
    if "ToSTNeT" in t or "ＴｏＳＴＮｅＴ" in t: return "tostnet_result" if "結果" in t else "tostnet_announcement"
    if "公開買付" in t and "結果" in t: return "tender_offer_result"
    if "公開買付" in t and "自己株式の取得" in t and "及び" in t: return "resolution_candidate"
    if "公開買付" in t: return "tender_offer_announcement"
    if ("取得に係る事項の決定" in t or "取得にかかる事項の決定" in t or "取得に関する事項の決定" in t or "取得枠" in t) and any(x in t for x in ("取得", "買付")): return "resolution_candidate"
    if any(x in t for x in ("市場買付", "市場買い付け", "取得状況", "取得結果", "取得終了", "取得完了", "取得状況（途中経過）")): return "monthly_status_candidate"
    if "消却" in t: return "cancellation"
    if "取得" in t or "買付" in t: return "other_buyback_related_review"
    return "other_self_share_related"

def parse_dt(value):
    value = (value or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S"):
        try: return datetime.strptime(value, fmt)
        except ValueError: pass
    raise ValueError(f"Unparseable publication_datetime: {value!r}")

def month_end(ym):
    y, m = map(int, ym.split("-"))
    return datetime(y, m, calendar.monthrange(y, m)[1], 23, 59, 59)

def month_range(start_ym, end_ym):
    y, m = map(int, start_ym.split("-"))
    ey, em = map(int, end_ym.split("-"))
    while (y, m) <= (ey, em):
        yield f"{y:04d}-{m:02d}"
        m += 1
        if m == 13: y, m = y + 1, 1

def build(input_csv, event_out, eligibility_out, monthly_out, cutoff_month):
    by_code = defaultdict(list)
    with Path(input_csv).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("title", "") or ""
            if not is_candidate_title(title): continue
            code = (row.get("company_code", "") or "").strip()
            if not code: continue
            row["_source_company_code"] = code
            row["_normalized_company_code"] = normalize_code(code)
            row["_dt"] = parse_dt(row.get("publication_datetime", ""))
            # Hard cutoff: exclude every disclosure published after the requested as-of month.
            if row["_dt"] > month_end(cutoff_month):
                continue
            row["_event_type"] = classify(title)
            by_code[code].append(row)

    event_rows, eligibility_rows, monthly_rows = [], [], []
    for code, rows in by_code.items():
        rows.sort(key=lambda r: (r["_dt"], str(r.get("id", ""))))
        eligible_company_name = ""
        eligible_company_name_asof = ""
        current_company_name = ""
        current_company_name_asof = ""
        counts = Counter()
        eligible_dt = None
        trigger_id = ""
        eligibility_counts = {}
        first_month = rows[0]["_dt"].strftime("%Y-%m")
        by_month = defaultdict(list)

        for row in rows:
            dt, et = row["_dt"], row["_event_type"]
            if row.get("company_name"):
                current_company_name = row["company_name"]
                current_company_name_asof = dt.isoformat(sep=" ")
            if et in ("resolution_candidate", "monthly_status_candidate", "tostnet_announcement", "tostnet_result"):
                counts[et] += 1
            if eligible_dt is None and counts["resolution_candidate"] >= 1 and (
                counts["monthly_status_candidate"] >= 2 or
                counts["tostnet_announcement"] + counts["tostnet_result"] >= 2
            ):
                eligible_dt = dt
                trigger_id = str(row.get("id", ""))
                eligibility_counts = {
                    "resolution": counts["resolution_candidate"],
                    "monthly_status": counts["monthly_status_candidate"],
                    "tostnet": counts["tostnet_announcement"] + counts["tostnet_result"]
                }
                eligible_company_name = current_company_name
                eligible_company_name_asof = current_company_name_asof
            is_eligible_now = eligible_dt is not None and dt >= eligible_dt
            out = {k: row.get(k, "") for k in ("id", "publication_datetime", "company_code", "title", "document_url")}
            out["source_company_name"] = row.get("company_name", "") or ""
            out["company_name"] = current_company_name
            out["source_company_code"] = row["_source_company_code"]
            out["normalized_company_code"] = row["_normalized_company_code"]
            out["market_data_code"] = market_data_code(row["_source_company_code"])
            out["company_name_asof_timestamp"] = current_company_name_asof
            out.update({
                "event_type": et,
                "eligibility_scope": "issuer_level_title_activity_screen_not_program_linked",
                "availability_timestamp": dt.isoformat(sep=" "),
                "availability_timestamp_source": "Yanoshin third-party TDnet index",
                "availability_timestamp_verification_status": "not_independently_verified_against_official_TDnet_history",
                "cumulative_resolution_count": counts["resolution_candidate"],
                "cumulative_monthly_status_count": counts["monthly_status_candidate"],
                "cumulative_tostnet_count": counts["tostnet_announcement"] + counts["tostnet_result"],
                "research_eligible_at_event": is_eligible_now,
                "eligibility_start_timestamp": eligible_dt.isoformat(sep=" ") if is_eligible_now else "",
                "eligibility_trigger_disclosure_id": trigger_id if is_eligible_now else "",
                "classification_status": "title_metadata_screen_only"
            })
            event_rows.append(out)
            by_month[dt.strftime("%Y-%m")].append(row)

        if eligible_dt:
            eligibility_rows.append({
                "company_code": code, "normalized_company_code": normalize_code(code),
                "market_data_code": market_data_code(code), "company_name": eligible_company_name,
                "company_name_asof_timestamp": eligible_company_name_asof,
                "eligibility_start_timestamp": eligible_dt.isoformat(sep=" "),
                "eligibility_trigger_disclosure_id": trigger_id,
                "eligibility_scope": "issuer_level_title_activity_screen_not_program_linked",
                "resolution_count_at_eligibility": eligibility_counts["resolution"],
                "monthly_status_count_at_eligibility": eligibility_counts["monthly_status"],
                "tostnet_count_at_eligibility": eligibility_counts["tostnet"],
                "rule": "resolution>=1 AND (monthly_status>=2 OR ToSTNeT_events>=2)",
                "status": "title_metadata_candidate_not_pdf_verified"
            })

        running = Counter()
        for ym in month_range(first_month, cutoff_month):
            month_rows = by_month.get(ym, [])
            for row in month_rows:
                et = row["_event_type"]
                if et in ("resolution_candidate", "monthly_status_candidate", "tostnet_announcement", "tostnet_result"):
                    running[et] += 1
                # Carry forward only the last issuer name observed by this month.
                if row.get("company_name"):
                    current_company_name = row["company_name"]
                    current_company_name_asof = row["_dt"].isoformat(sep=" ")
            asof = month_end(ym)
            eligible_asof = eligible_dt is not None and eligible_dt <= asof
            monthly_rows.append({
                "company_code": code, "normalized_company_code": normalize_code(code),
                "market_data_code": market_data_code(code),
                "company_name": current_company_name,
                "company_name_asof_timestamp": current_company_name_asof,
                "snapshot_month": ym,
                "available_at": asof.isoformat(sep=" "),
                "availability_timestamp_source": "derived month-end from third-party index publication_datetime",
                "availability_timestamp_verification_status": "not_independently_verified_against_official_TDnet_history",
                "cumulative_resolution_count": running["resolution_candidate"],
                "cumulative_monthly_status_count": running["monthly_status_candidate"],
                "cumulative_tostnet_count": running["tostnet_announcement"] + running["tostnet_result"],
                "research_eligible_asof_month_end": eligible_asof,
                "eligibility_scope": "issuer_level_title_activity_screen_not_program_linked",
                "eligibility_start_timestamp": eligible_dt.isoformat(sep=" ") if eligible_asof else "",
                "classification_status": "title_metadata_screen_only"
            })

    event_rows.sort(key=lambda r: (r["company_code"], r["publication_datetime"], r["id"]))
    eligibility_rows.sort(key=lambda r: r["company_code"])
    monthly_rows.sort(key=lambda r: (r["company_code"], r["snapshot_month"]))
    def write(path, rows):
        if not rows:
            Path(path).write_text("", encoding="utf-8"); return
        with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    write(event_out, event_rows); write(eligibility_out, eligibility_rows); write(monthly_out, monthly_rows)
    cutoff = month_end(cutoff_month)
    normalized_code_groups = defaultdict(set)
    for raw_code in by_code:
        normalized_code_groups[normalize_code(raw_code)].add(raw_code)
    normalized_code_collisions = {
        normalized: sorted(raw_codes)
        for normalized, raw_codes in normalized_code_groups.items()
        if len(raw_codes) > 1
    }
    return {
        "companies_with_self_share_titles": len(by_code),
        "normalized_company_code_groups": len(normalized_code_groups),
        "normalized_company_code_collisions": normalized_code_collisions,
        "event_rows": len(event_rows),
        "eligible_companies_ever_in_input": len(eligibility_rows),
        "eligible_companies_asof_cutoff_month_end": sum(parse_dt(r["eligibility_start_timestamp"]) <= cutoff for r in eligibility_rows),
        "monthly_snapshot_rows": len(monthly_rows),
        "eligible_monthly_snapshot_rows": sum(bool(r["research_eligible_asof_month_end"]) for r in monthly_rows),
        "cutoff_month": cutoff_month,
        "event_ids_unique": len({r["id"] for r in event_rows}) == len(event_rows),
        "eligibility_rule": "resolution>=1 AND (monthly_status>=2 OR ToSTNeT_events>=2)",
        "limitation": "Title metadata screening only; PDF validation and actual buyback amounts are separate gates."
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True); ap.add_argument("--events", required=True)
    ap.add_argument("--eligibility", required=True); ap.add_argument("--monthly", required=True)
    ap.add_argument("--cutoff-month", default="2026-11")
    args = ap.parse_args()
    print(json.dumps(build(args.input, args.events, args.eligibility, args.monthly, args.cutoff_month), ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
