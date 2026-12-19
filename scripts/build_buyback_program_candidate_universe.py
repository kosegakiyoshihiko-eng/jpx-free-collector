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


def normalize_company_code(value):
    code = str(value or "").strip().upper()
    if len(code) == 4 and code.isdigit():
        return code + "0"
    return code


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
    if "公開買付" in t and "結果" in t:
        return "tender_offer_result"
    if "公開買付" in t and "自己株式の取得" in t and "及び" in t:
        return "resolution_candidate"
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
        "first_date": "", "last_date": "", "disclosure_ids": [],
        "source_company_codes": set(), "name_observations": []
    })
    with pathlib.Path(input_csv).open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("title", "") or ""
            if not is_candidate_title(title):
                continue
            source_code = str(row.get("company_code", "")).strip()
            code = normalize_company_code(source_code)
            name = row.get("company_name", "")
            if not code:
                continue
            g = groups[code]
            g["source_company_codes"].add(source_code)
            if name:
                g["name_observations"].append((row.get("publication_datetime", ""), name))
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
    for code, g in groups.items():
        program_candidate = (
            g["resolution_candidates"] >= 1
            and (g["monthly_status_candidates"] >= min_status or g["tostnet_disclosures"] >= 2)
        )
        names = sorted({name for _, name in g["name_observations"] if name})
        ordered_names = sorted(g["name_observations"], key=lambda x: x[0])
        first_name = ordered_names[0][1] if ordered_names else ""
        last_name = ordered_names[-1][1] if ordered_names else ""
        results.append({
            "company_code": code,
            "company_name": first_name,
            "first_observed_company_name": first_name,
            "last_observed_company_name": last_name,
            "company_name_variants": ";".join(names),
            "source_company_codes": ";".join(sorted(g["source_company_codes"])),
            **{k: v for k, v in g.items() if k not in {"disclosure_ids", "source_company_codes", "name_observations"}},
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
