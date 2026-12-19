import csv
import importlib.util
import pathlib
import tempfile

spec = importlib.util.spec_from_file_location(
    "coverage_audit", "scripts/audit_buyback_candidate_coverage.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    all_path = root / "all.csv"
    candidate_path = root / "candidates.csv"
    fields = ["id", "publication_datetime", "company_code", "company_name", "title", "document_url"]
    all_rows = [
        ["1", "2026-01-01 10:00:00", "1234", "A", "自己株式の取得状況", "https://x/1.pdf"],
        ["2", "2026-01-02 10:00:00", "5678", "B", "自己株式の市場買付に関するお知らせ", "https://x/2.pdf"],
        ["3", "2026-01-03 10:00:00", "9012", "C", "（訂正）自己株式の買付状況に関するお知らせ", "https://x/3.pdf"],
        ["4", "2026-01-04 10:00:00", "3456", "D", "決算短信", "https://x/4.pdf"],
        ["5", "2026-01-05 10:00:00", "4567", "E", "自己株式（普通株式）の取得状況及び取得終了に関するお知らせ", "https://x/5.pdf"],
        ["6", "2026-01-06 10:00:00", "6789", "F", "自己株式の市場買い付けに関するお知らせ", "https://x/6.pdf"],
        ["7", "2026-01-07 10:00:00", "7890", "G", "自己株取得に係る事項の決定に関するお知らせ", "https://x/7.pdf"],
        ["8", "2026-01-08 10:00:00", "1111", "H", "譲渡制限付株式報酬としての自己株式の処分に関するお知らせ", "https://x/8.pdf"],
        ["9", "2026-01-09 10:00:00", "2222", "I", "自己株式の消却に関するお知らせ", "https://x/9.pdf"],
    ]
    with all_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(fields); w.writerows(all_rows)
    with candidate_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(fields); w.writerow(all_rows[0])
    result = mod.audit(all_path, candidate_path, root / "out")
    assert result["all_disclosure_rows"] == 9
    assert result["candidate_rows"] == 1
    assert result["missed_keyword_candidate_rows"] == 5
    assert result["missed_correction_rows"] == 1
    assert result["missed_non_correction_rows"] == 4
    assert result["unmatched_self_share_title_rows"] == 2
    assert result["unmatched_self_share_title_categories"]["equity_compensation_or_disposal"] == 1
    assert result["unmatched_self_share_title_categories"]["treasury_share_cancellation"] == 1
    unmatched_csv = root / "out" / "unmatched_self_share_titles.csv"
    with unmatched_csv.open(encoding="utf-8-sig", newline="") as f:
        unmatched_output = list(csv.DictReader(f))
    assert len(unmatched_output) == 2
    assert all(r["audit_category"] for r in unmatched_output)
    assert (root / "out" / "missed_candidate_review.csv").exists()
print("PASS: title coverage, correction separation, candidate review outputs")
