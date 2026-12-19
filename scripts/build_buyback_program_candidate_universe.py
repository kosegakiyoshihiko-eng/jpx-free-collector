"""Build a company-level candidate universe for buyback program research.

This is a metadata/title screen, not a confirmed buyback event classifier.
It counts issuer disclosures containing own-share terms and separates
resolution, monthly-status, ToSTNeT, correction and disposal title patterns.
"""
import argparse
import csv
import json
import pathlib
import re
from collections import defaultdict


def classify(title):
    t = title or ""
    if "訂正" in t:
        return "correction"
    if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式", t) and ("取得条項" in t or "金銭対価" in t):
        return "preferred_share_redemption"
    if any(x in t for x in ("社員持株会", "譲渡制限付株式", "株式報酬")):
        return "treasury_disposal"
    if "ToSTNeT" in t or "ＴｏＳＴＮｅＴ" in t:
        return "tostnet_result" if "結果" in t else "tostnet_announcement"
    if (("決定" in t or "取得に係る事項" in t) and any(x in t for x in ("取得", "買付"))):
        return "resolution_candidate"
    if any(x in t for x in ("市場買付", "市場買い付け", "取得状況", "取得結果", "取得終了", "取得完了")):
        return "monthly_status_candidate"
    if "公開買付" in t:
        return "tender_offer"
    if "消却" in t:
        return "cancellation"
    return "other_self_share_related"


def build(input_csv, output_csv, min_status=2):
    groups = defaultdict(lambda: {
        "self_share_disclosures": 0, "resolution_candidates": 0,
        "monthly_status_candidates": 0, "tostnet_disclosures": 0,
        "correction_disclosures": 0, "treasury_disposals": 0,
        "first_date": "", "last_date": "", "disclosure_ids": []
    })
    with pathlib.Path(input_csv).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("title", "") or ""
            if not ("自己株式" in title or "自社株" in title):
                continue
            code = str(row.get("company_code", "")).strip()
            name = row.get("company_name", "")
            if not code:
                continue
            key = (code, name)
            g = groups[key]
            g["self_share_disclosures"] += 1
            et = classify(title)
            if et == "resolution_candidate":
                g["resolution_candidates"] += 1
            elif et == "monthly_status_candidate":
                g["monthly_status_candidates"] += 1
            elif et in ("tostnet_announcement", "tostnet_result"):
                g["tostnet_disclosures"] += 1
            elif et == "correction":
                g["correction_disclosures"] += 1
            elif et == "treasury_disposal":
                g["treasury_disposals"] += 1
            d = row.get("publication_datetime", "")
            if d and (not g["first_date"] or d < g["first_date"]):
                g["first_date"] = d
            if d and (not g["last_date"] or d > g["last_date"]):
                g["last_date"] = d
            if row.get("id"):
                g["disclosure_ids"].append(row["id"])

    results = []
    for (code, name), g in groups.items():
        program_candidate = (
            g["resolution_candidates"] >= 1
            and (g["monthly_status_candidates"] >= min_status or g["tostnet_disclosures"] >= 2)
        )
        results.append({
            "company_code": code,
            "company_name": name,
            **{k: v for k, v in g.items() if k != "disclosure_ids"},
            "program_research_candidate": program_candidate,
            "screening_rule": f"resolution>=1 and (monthly_status>={min_status} or ToSTNeT>=2)",
            "source_disclosure_ids": ";".join(g["disclosure_ids"]),
            "classification_status": "title_metadata_screen_only_not_pdf_verified"
        })
    results.sort(key=lambda r: (
        not r["program_research_candidate"],
        -r["monthly_status_candidates"],
        -r["tostnet_disclosures"],
        -r["resolution_candidates"],
        -r["self_share_disclosures"],
        r["company_code"]
    ))
    fields = list(results[0]) if results else []
    with pathlib.Path(output_csv).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if fields:
            w.writeheader()
            w.writerows(results)
    summary = {
        "companies_with_self_share_title": len(results),
        "program_research_candidates": sum(r["program_research_candidate"] for r in results),
        "min_monthly_status_count": min_status,
        "precision_recall_status": "not_estimated_title_screen_only",
        "top_50_output": str(output_csv)
    }
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--min-status", type=int, default=2)
    args = ap.parse_args()
    print(json.dumps(build(args.input, args.output, args.min_status), ensure_ascii=False))
