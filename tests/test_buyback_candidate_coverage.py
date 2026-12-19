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
    ]
    with all_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(fields); w.writerows(all_rows)
    with candidate_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(fields); w.writerow(all_rows[0])
    result = mod.audit(all_path, candidate_path, root / "out")
    assert result["all_disclosure_rows"] == 4
    assert result["candidate_rows"] == 1
    assert result["missed_keyword_candidate_rows"] == 2
    assert result["missed_correction_rows"] == 1
    assert result["missed_non_correction_rows"] == 1
    assert result["unmatched_self_share_title_rows"] == 0
    assert (root / "out" / "missed_candidate_review.csv").exists()
print("PASS: title coverage, correction separation, candidate review outputs")
