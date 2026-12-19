import argparse
import csv
import json
import pathlib
import re
from collections import Counter

KEYWORDS = [
    "自己株式の取得", "自己株式取得", "自社株買い", "自己株式立会外買付",
    "ToSTNeT-3", "ToSTNeT－3", "自己株式の公開買付け", "自己株式の取得状況",
    "自己株式の市場買付", "立会市場における取引による自己株式の買付け",
    "自己株式の買付状況", "自己株式の買付けに関する",
    "自己株式（普通株式）の取得状況", "自己株式（普通株式）取得",
    "自己株式の市場買い付け", "自己株式に取得状況", "自己株式 の取得状況",
    "自己株式の立会外買付取引", "自己株取得に係る事項",
    "自己株式の消却および取得枠設定", "自己株式に係る取得",
]
REQUIRED = ["id", "publication_datetime", "company_code", "company_name", "title", "document_url"]


def read_csv(path):
    with pathlib.Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def is_candidate(title):
    t = title or ""
    return any(k.casefold() in t.casefold() for k in KEYWORDS)


def classify_unmatched_self_share(title):
    t = title or ""
    rules = [
        ("equity_compensation_or_disposal", r"譲渡制限付株式|株式報酬|従業員持株会|インセンティブ|役員.*報酬"),
        ("treasury_share_cancellation", r"自己株式.*消却|自己株式消却"),
        ("third_party_allotment_or_disposal", r"第三者割当.*自己株式.*処分|自己株式.*処分.*第三者割当"),
        ("warrant_or_stock_option", r"新株予約権|ストックオプション|行使状況"),
        ("fractional_share_purchase", r"端数.*自己株式.*買取|自己株式.*端数.*買取"),
        ("trust_or_employee_plan", r"信託.*自己株式|自己株式.*信託|ESOP|BBT"),
        ("market_buyback_or_execution_status", r"市場買付|市場買い付け|立会市場|ToSTNeT|取得状況|取得結果|取得終了|取得完了"),
        ("free_or_compensatory_acquisition", r"無償取得|無償.*自己株式"),
        ("other_self_share_related", r".*"),
    ]
    for category, pattern in rules:
        if re.search(pattern, t):
            return category
    return "other_self_share_related"


def audit(all_path, candidate_path, out_dir):
    all_rows = read_csv(all_path)
    candidate_rows = read_csv(candidate_path)
    all_ids = [r.get("id", "") for r in all_rows]
    candidate_ids = [r.get("id", "") for r in candidate_rows]
    candidate_id_set = set(candidate_ids)
    all_by_id = {r.get("id", ""): r for r in all_rows if r.get("id", "")}

    missing = [r for r in all_rows if r.get("id", "") not in candidate_id_set and is_candidate(r.get("title", ""))]
    unmatched_self_share = [
        r for r in all_rows
        if r.get("id", "") not in candidate_id_set
        and "自己株式" in (r.get("title", "") or "")
        and not is_candidate(r.get("title", ""))
    ]
    applications = [r for r in candidate_rows if "応募" in (r.get("title", "") or "")]
    corrections = [r for r in candidate_rows if "訂正" in (r.get("title", "") or "")]
    unmatched_categories = Counter(classify_unmatched_self_share(r.get("title", "")) for r in unmatched_self_share)

    def write_rows(name, rows, include_category=False):
        path = out_dir / name
        extra = ["audit_category"] if include_category else []
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REQUIRED + extra + ["audit_flags"])
            writer.writeheader()
            for row in rows:
                flags = []
                title = row.get("title", "") or ""
                if "訂正" in title:
                    flags.append("correction")
                if "応募" in title:
                    flags.append("application")
                output = {k: row.get(k, "") for k in REQUIRED}
                if include_category:
                    output["audit_category"] = classify_unmatched_self_share(title)
                output["audit_flags"] = ";".join(flags)
                writer.writerow(output)
        return path

    out_dir.mkdir(parents=True, exist_ok=True)
    write_rows("missed_candidate_review.csv", missing)
    write_rows("unmatched_self_share_titles.csv", unmatched_self_share, include_category=True)
    write_rows("application_review.csv", applications)
    write_rows("correction_review.csv", corrections)

    missing_title_counts = Counter(r.get("title", "") for r in missing)
    result = {
        "all_disclosure_rows": len(all_rows),
        "all_disclosure_unique_ids": len(set(all_ids)),
        "candidate_rows": len(candidate_rows),
        "candidate_unique_ids": len(set(candidate_ids)),
        "candidate_missing_required_fields": {
            field: sum(1 for r in candidate_rows if not (r.get(field, "") or "").strip())
            for field in REQUIRED
        },
        "missed_keyword_candidate_rows": len(missing),
        "missed_keyword_candidate_unique_ids": len({r.get("id", "") for r in missing}),
        "missed_correction_rows": sum(1 for r in missing if "訂正" in (r.get("title", "") or "")),
        "missed_non_correction_rows": sum(1 for r in missing if "訂正" not in (r.get("title", "") or "")),
        "unmatched_self_share_title_rows": len(unmatched_self_share),
        "unmatched_self_share_title_categories": dict(unmatched_categories.most_common()),
        "application_title_rows_in_candidates": len(applications),
        "correction_title_rows_in_candidates": len(corrections),
        "top_missed_titles": [{"title": k, "count": v} for k, v in missing_title_counts.most_common(50)],
        "limitations": [
            "Title-keyword coverage audit only; not a PDF-grounded precision or recall estimate.",
            "A missed title is a review candidate, not proof of an actual issuer buyback.",
            "Application and correction events require issuer/target/actor-level event decomposition.",
            "The candidate universe itself may be incomplete if the third-party index omits disclosures."
        ]
    }
    (out_dir / "candidate_coverage_audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", default="buyback_data/tdnet_all_disclosures.csv")
    parser.add_argument("--candidates", default="buyback_data/tdnet_buyback_candidates.csv")
    parser.add_argument("--out", default="buyback_data/coverage_audit")
    args = parser.parse_args()
    print(json.dumps(audit(args.all, args.candidates, pathlib.Path(args.out)), ensure_ascii=False, indent=2))
