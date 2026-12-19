import importlib.util
import tempfile
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    "full_program_link_builder","scripts/build_full_universe_program_links.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

events=[
 {"id":"R1","company_code":"12340","company_name":"A社","publication_datetime":"2026-01-01T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"},
 {"id":"M1","company_code":"12340","company_name":"A社","publication_datetime":"2026-02-02T15:30:00",
  "event_type":"monthly_status_candidate","title":"自己株式の取得状況に関するお知らせ"},
 {"id":"C1","company_code":"12340","company_name":"A社","publication_datetime":"2026-03-02T15:30:00",
  "event_type":"monthly_status_candidate","title":"自己株式の取得状況及び取得終了に関するお知らせ"},
 {"id":"R2","company_code":"12340","company_name":"A社","publication_datetime":"2026-08-01T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"},
 {"id":"M2","company_code":"12340","company_name":"A社","publication_datetime":"2026-08-15T15:30:00",
  "event_type":"monthly_status_candidate","title":"自己株式の取得状況に関するお知らせ"},
 {"id":"P1","company_code":"56780","company_name":"B社","publication_datetime":"2026-01-05T15:30:00",
  "event_type":"preferred_share_redemption","title":"優先株式の取得条項に基づく取得に関するお知らせ"},
]
registry=[
 {"program_id":"P-CANON","company_code":"1234","company_name":"A社",
  "resolution_disclosure_id":"R1","completion_disclosure_id":"C1",
  "resolution_date":"2026-01-01","period_start":"2026-01-02","period_end":"2026-03-31",
  "source_level":"issuer_pdf_verified","pitr_ready":"false","price_join_ready":"false","backtest_allowed":"false"},
 {"program_id":"P-NO-EVENT","company_code":"5678","company_name":"B社",
  "resolution_disclosure_id":"","completion_disclosure_id":"",
  "resolution_date":"2026-04-01","period_start":"2026-04-02","period_end":"2026-12-31",
  "source_level":"issuer_pdf_verified_no_buyback_execution","pitr_ready":"false","price_join_ready":"false","backtest_allowed":"false"}
]
with tempfile.TemporaryDirectory() as td:
 out=Path(td)
 summary=mod.build(events,registry,out)
 links=mod.read_csv(out/"program_event_link_candidates.csv")
 programs=mod.read_csv(out/"program_candidate_master.csv")
 byid={r["disclosure_id"]:r for r in links}
 pby={r["program_id"]:r for r in programs}

 assert summary["input_event_rows"]==6
 assert summary["unique_disclosure_ids"]==6
 assert summary["duplicate_disclosure_ids"]==0
 assert summary["resolution_candidate_event_rows"]==2
 assert summary["program_candidate_master_rows"]==3
 assert summary["canonical_registry_programs_matched"]==1
 assert summary["canonical_registry_programs_total"]==2
 assert summary["canonical_registry_programs_without_candidate_event"]==1
 assert summary["registry_only_program_rows"]==1
 assert summary["title_metadata_only_program_candidates"]==1
 assert summary["linked_event_rows"]==5
 assert summary["unlinked_event_rows"]==1
 assert summary["excluded_event_type_rows"]==1

 assert byid["R1"]["program_id"]=="P-CANON"
 assert byid["R1"]["link_confidence"]=="high"
 assert byid["M1"]["program_id"]=="P-CANON"
 assert byid["M1"]["link_method"]=="verified_registry_period_match"
 assert byid["C1"]["program_id"]=="P-CANON"
 assert byid["C1"]["link_method"]=="verified_registry_completion"
 assert byid["R2"]["link_method"]=="title_candidate_resolution_anchor"
 assert byid["R2"]["link_confidence"]=="low"
 assert byid["R2"]["program_link_review_required"]=="True"
 assert byid["M2"]["program_id"]==byid["R2"]["program_id"]
 assert byid["M2"]["link_confidence"]=="low"
 assert byid["P1"]["link_method"]=="excluded_event_type"
 assert pby["P-CANON"]["canonical_registry_match"]=="true"
 candidate=[r for r in programs if r["canonical_registry_match"]=="false"]
 assert len(candidate)==1 and candidate[0]["source_level"]=="title_metadata_candidate_only"
 assert pby["P-NO-EVENT"]["resolution_link_method"]=="canonical_registry_only_no_candidate_event"
 assert pby["P-NO-EVENT"]["program_link_review_required"] is True
 assert all(r["backtest_allowed"]=="false" for r in programs)

 # Duplicate event IDs fail closed before any output is accepted.
 try:
  mod.build(events+[dict(events[0])],registry,out/"duplicate")
 except ValueError as e:
  assert "duplicate disclosure IDs" in str(e)
 else:
  raise AssertionError("duplicate event IDs were not rejected")

print("PASS: local-only full-universe linkage, verified registry anchor/period/completion, title-only provisional candidate, excluded event, unique IDs and no backtest permission")
