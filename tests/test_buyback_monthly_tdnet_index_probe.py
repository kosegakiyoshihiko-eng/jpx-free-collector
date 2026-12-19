import importlib.util

spec=importlib.util.spec_from_file_location(
    "tdnet_probe","scripts/probe_buyback_monthly_tdnet_index.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

monthly=[
 {"source_disclosure_id":"1244565","company_code":"87660","program_id":"BBP-TM-20260323-8766","resolution_date":"2026-03-23","reporting_period":"2026-04","source_reconciliation_required":"false"},
 {"source_disclosure_id":"1257874","company_code":"8766","program_id":"BBP-TM-20260520-8766","resolution_date":"2026-05-20","reporting_period":"2026-05","source_reconciliation_required":"false"},
 {"source_disclosure_id":"1290099","company_code":"87660","program_id":"BBP-TM-20260520-8766","resolution_date":"2026-05-20","reporting_period":"2026-10","source_reconciliation_required":"true"},
 {"source_disclosure_id":"9999999","company_code":"87660","resolution_date":"2026-05-20","reporting_period":"2026-11","source_reconciliation_required":"true"},
 {"source_disclosure_id":"7654321","company_code":"87660","resolution_date":"2026-05-20","reporting_period":"2026-12","source_reconciliation_required":"true"},
]
metadata=[
 {"id":"1244565","company_code":"87660","pubdate":"2026-05-08 11:00:00","company_name":"東京海上HD","title":"自己株式の取得状況","document_url":"https://example.invalid/1.pdf"},
 {"id":"1257874","company_code":"87660","pubdate":"2026-06-05 17:00:00","company_name":"東京海上HD","title":"自己株式の取得状況（2026年5月20日決議分）","document_url":"https://example.invalid/2.pdf"},
 {"id":"1290099","company_code":"87660","pubdate":"2026-11-06 11:00:00","company_name":"東京海上HD","title":"自己株式の取得状況","document_url":"https://example.invalid/3.pdf"},
 {"id":"9999999","company_code":"11110","pubdate":"2026-11-07 11:00:00","company_name":"別会社","title":"誤コード","document_url":"https://example.invalid/4.pdf"},
 {"id":"7654321","company_code":"87660","pubdate":"2026-11-08 11:00:00","company_name":"東京海上HD","title":"重複1","document_url":"https://example.invalid/5.pdf"},
 {"id":"7654321","company_code":"87660","pubdate":"2026-11-08 11:01:00","company_name":"東京海上HD","title":"重複2","document_url":"https://example.invalid/6.pdf"},
]
rows,summary=mod.reconcile(monthly,metadata)
byid={r["source_disclosure_id"]:r for r in rows}
assert summary["monthly_source_rows"]==5
assert summary["exact_id_and_issuer_matches"]==3
assert summary["hold_rows"]==2
assert byid["1244565"]["status"]=="EXACT_ID_AND_ISSUER_MATCH"
assert byid["1244565"]["publication_datetime"]=="2026-05-08 11:00:00"
assert byid["1244565"]["canonical_program_key"]=="87660|2026-03-23"
assert byid["1257874"]["canonical_program_key"]=="87660|2026-05-20"
assert byid["1290099"]["source_reconciliation_required"]=="true"
assert byid["9999999"]["status"]=="HOLD_COMPANY_CODE_MISMATCH"
assert byid["7654321"]["status"]=="HOLD_DUPLICATE_ID"
assert all(r["official_tdnet_timestamp_status"]=="NOT_OFFICIAL_THIRD_PARTY_PROXY" for r in rows)
assert summary["official_timestamp_verified"] is False
assert summary["pdf_content_verified"] is False
assert summary["program_link_assigned"] is False
print("PASS: exact-ID public index probe, normalized issuer code, parallel canonical keys, source hold preservation, mismatch/duplicate fail-closed, no official timestamp or PDF claim")


# Yanoshin JSON2 may wrap each row in a top-level Tdnet object.
wrapped=[{"Tdnet":metadata[0]},{"Tdnet":metadata[1]}]
assert mod.unwrap_items(wrapped)==metadata[:2]
assert mod.unwrap_items(metadata[:2])==metadata[:2]
print("PASS: Yanoshin JSON2 Tdnet envelope unwrapping")


# Exact metadata matches are then linked to the 21-row canonical registry.
registry=[
 {"program_id":"BBP-TM-20260323","company_code":"87660","resolution_date":"2026-03-23",
  "period_start":"2026-04-01","period_end":"2026-09-18","source_status":"issuer_tdnet_verified"},
 {"program_id":"BBP-TM-20260520","company_code":"87660","resolution_date":"2026-05-20",
  "period_start":"2026-05-21","period_end":"2026-12-23","source_status":"issuer_tdnet_verified_edinet_crosscheck_required"},
]
monthly_link=[
 {"source_disclosure_id":"1244565","company_code":"87660","program_id":"BBP-TM-20260323-8766","resolution_date":"2026-03-23","reporting_period":"2026-04","source_reconciliation_required":"false"},
 {"source_disclosure_id":"1257874","company_code":"87660","program_id":"BBP-TM-20260520-8766","resolution_date":"2026-05-20","reporting_period":"2026-05","source_reconciliation_required":"false"},
 {"source_disclosure_id":"1290099","company_code":"87660","program_id":"BBP-TM-20260520-8766","resolution_date":"2026-05-20","reporting_period":"2026-10","source_reconciliation_required":"true"},
]
meta_link=[
 {"id":"1244565","company_code":"87660","pubdate":"2026-05-08 11:00:00","company_name":"東京海上","title":"自己株式の取得状況","document_url":"https://example.invalid/a.pdf"},
 {"id":"1257874","company_code":"87660","pubdate":"2026-06-05 17:00:00","company_name":"東京海上","title":"自己株式の取得状況","document_url":"https://example.invalid/b.pdf"},
 {"id":"1290099","company_code":"87660","pubdate":"2026-11-06 11:00:00","company_name":"東京海上","title":"自己株式の取得状況","document_url":"https://example.invalid/c.pdf"},
]
reconciled, _ = mod.reconcile(monthly_link, meta_link)
linked, link_summary = mod.link_monthly_rows(reconciled, registry)
byid={r["source_disclosure_id"]:r for r in linked}
assert link_summary["program_linked_rows"]==3
assert byid["1244565"]["canonical_program_id"]=="BBP-TM-20260323"
assert byid["1257874"]["canonical_program_id"]=="BBP-TM-20260520"
assert byid["1290099"]["canonical_program_id"]=="BBP-TM-20260520"
assert byid["1244565"]["program_link_confidence"]=="medium"
assert byid["1257874"]["program_link_confidence"]=="medium"
assert byid["1290099"]["program_link_confidence"]=="low"
assert byid["1290099"]["source_reconciliation_required"]=="true"
assert byid["1244565"]["source_program_id"]=="BBP-TM-20260323-8766"
assert set(link_summary["canonical_program_ids"])=={"BBP-TM-20260323","BBP-TM-20260520"}
print("PASS: exact-ID monthly metadata links to two canonical programs; row-level reconciliation hold remains low confidence")

# Live CI probe re-run marker: 2026-12-20.
