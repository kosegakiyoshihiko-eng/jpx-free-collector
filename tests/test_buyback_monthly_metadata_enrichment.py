import importlib.util

spec=importlib.util.spec_from_file_location(
    "monthly_enrichment","scripts/enrich_buyback_monthly_metadata.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

monthly=[
 {"source_disclosure_id":"1244565","company_code":"8766",
  "program_id":"BBP-TM-20260323-8766","canonical_program_key":"87660|2026-03-23","resolved_canonical_program_id":"BBP-TM-20260323",
  "reporting_period":"2026-04-01/2026-04-30","source_reconciliation_required":"false",
  "continuity_status_v3":"FIRST_SNAPSHOT"},
 {"source_disclosure_id":"1257874","company_code":"87660",
  "canonical_program_key":"87660|2026-05-20","resolved_canonical_program_id":"BBP-TM-20260520",
  "reporting_period":"2026-05-21/2026-05-31","source_reconciliation_required":"false",
  "continuity_status_v3":"FIRST_SNAPSHOT"},
 {"source_disclosure_id":"1290099","company_code":"87660",
  "canonical_program_key":"87660|2026-05-20","resolved_canonical_program_id":"BBP-TM-20260520",
  "reporting_period":"2026-10-01/2026-10-31","source_reconciliation_required":"true",
  "continuity_status_v3":"PASS"},
 {"source_disclosure_id":"9999999","company_code":"87660",
  "canonical_program_key":"87660|2026-05-20","source_reconciliation_required":"true"},
 {"source_disclosure_id":"1234567","company_code":"99990"},
 {"source_disclosure_id":"7654321","company_code":"87660"},
 {"source_disclosure_id":"888888","company_code":"7509","resolution_date":"2022-05-13"},
]
metadata=[
 {"id":"1244565","company_code":"87660","publication_datetime":"2026-05-08 11:00:00",
  "company_name":"東京海上HD","title":"自己株式の取得状況に関するお知らせ","document_url":"https://example.invalid/a.pdf"},
 {"id":"1257874","company_code":"87660","publication_datetime":"2026-06-05 17:00:00",
  "company_name":"東京海上HD","title":"自己株式の取得状況に関するお知らせ（2026年5月20日決議分）","document_url":"https://example.invalid/b.pdf"},
 {"id":"1290099","company_code":"87660","publication_datetime":"2026-11-06 11:00:00",
  "company_name":"東京海上HD","title":"自己株式の取得状況に関するお知らせ","document_url":"https://example.invalid/c.pdf"},
 {"id":"1234567","company_code":"11110","publication_datetime":"2026-01-01 10:00:00",
  "company_name":"別会社","title":"自己株式の取得状況","document_url":"https://example.invalid/d.pdf"},
 {"id":"7654321","company_code":"87660","publication_datetime":"2026-01-01 10:00:00",
  "company_name":"東京海上HD","title":"重複1","document_url":"https://example.invalid/e.pdf"},
 {"id":"7654321","company_code":"87660","publication_datetime":"2026-01-01 10:01:00",
  "company_name":"東京海上HD","title":"重複2","document_url":"https://example.invalid/f.pdf"},
]
out,summary=mod.enrich(monthly,metadata)
byid={r["source_disclosure_id"]:r for r in out}
assert len(out)==len(monthly)
assert summary["monthly_source_rows"]==7
assert summary["duplicate_metadata_disclosure_id_groups"]==1

# Exact ID + normalized issuer-code match fills only missing metadata.
a=byid["1244565"]
assert a["metadata_enrichment_status"]=="EXACT_ID_MATCH"
assert a["publication_datetime"]=="2026-05-08 11:00:00"
assert a["title"]=="自己株式の取得状況に関するお知らせ"
assert a["event_type"]=="monthly_status_candidate"
assert a["canonical_program_key"]=="87660|2026-03-23"
assert a["source_program_id"]=="BBP-TM-20260323-8766"
assert a["resolved_canonical_program_id"]=="BBP-TM-20260323"
assert a["source_reconciliation_required"]=="false"
assert a["event_time_source"]=="third_party_TDnet_index"
assert a["event_time_official_verification"]=="NOT_VERIFIED"

# Parallel programs are preserved by exact canonical keys; never merged by issuer alone.
b=byid["1257874"]
assert b["canonical_program_key"]=="87660|2026-05-20"
assert b["resolved_canonical_program_id"]=="BBP-TM-20260520"
assert b["publication_datetime"]=="2026-06-05 17:00:00"

# Source reconciliation hold is preserved, even after successful metadata enrichment.
c=byid["1290099"]
assert c["metadata_enrichment_status"]=="EXACT_ID_MATCH"
assert c["source_reconciliation_required"]=="true"
assert c["continuity_status_v3"]=="PASS"

# Mismatch, missing ID, and duplicate metadata IDs fail closed.
assert byid["1234567"]["metadata_enrichment_status"]=="HOLD_COMPANY_CODE_MISMATCH"
assert byid["9999999"]["metadata_enrichment_status"]=="HOLD_DISCLOSURE_ID_NOT_FOUND_IN_INDEX"
assert byid["7654321"]["metadata_enrichment_status"]=="HOLD_DUPLICATE_DISCLOSURE_ID_IN_INDEX"

# If the monthly ledger lacks a canonical key, derive it only from explicit
# source company code + resolution_date, then let the canonical registry validate it.
assert byid["888888"]["canonical_program_key"]=="75090|2022-05-13"
assert byid["888888"]["canonical_program_key_validation"]=="DERIVED_FROM_EXPLICIT_SOURCE_CODE_AND_RESOLUTION_DATE"

# The script never manufactures an official timestamp or assigns a program ID.
assert byid["1244565"]["program_id"]=="BBP-TM-20260323-8766"
assert all("canonical_program_id" not in r for r in out)
assert all(r.get("event_time_official_verification","") in ("NOT_VERIFIED","") for r in out)

print("PASS: exact-ID monthly metadata enrichment, 4/5-digit issuer normalization, overlapping canonical keys, source-flag preservation, mismatch/missing/duplicate fail-closed, no invented official timestamp or program link")
