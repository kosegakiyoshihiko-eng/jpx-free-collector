import csv
from pathlib import Path

path = Path("data/buyback_supplemental_disclosures.csv")
with path.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == 1
r = rows[0]
assert r["supplemental_event_key"] == "SUPP-JPX-17120-20240607-140120240607524142"
assert r["source_system"] == "JPX_official_disc"
assert r["source_document_id"] == "140120240607524142"
assert r["source_disclosure_id"] == ""
assert r["publication_date"] == "2024-06-07"
assert r["publication_datetime"] == ""
assert r["publication_timestamp_status"] == "DATE_ONLY_OFFICIAL_PDF_NO_TIME"
assert r["company_code"] == "17120"
assert r["canonical_program_id"] == "BBP-DAISEKI-S-20240522"
assert r["resolution_disclosure_id"] == "1013280"
assert r["period_actual_shares"] == "30000"
assert r["period_actual_amount_yen"] == "29931100"
assert r["cumulative_actual_shares"] == "40000"
assert r["cumulative_actual_amount_yen"] == "39825400"
assert r["pdf_sha256"] == ""
assert r["pdf_hash_status"] == "NOT_COMPUTED_PDF_NOT_AVAILABLE_IN_CURRENT_RUNTIME"
assert r["alpha_eligibility"] == "TIMESTAMP_HOLD_NOT_BACKTEST_ELIGIBLE"
print("PASS: known JPX official disclosure absent from third-party index is retained separately without fabricated ID/time")
