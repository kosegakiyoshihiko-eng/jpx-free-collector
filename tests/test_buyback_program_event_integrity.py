import importlib.util

spec = importlib.util.spec_from_file_location(
    "program_event_integrity", "scripts/audit_buyback_program_event_integrity.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

master = [
    {"program_id":"P1","company_code":"1234","company_name":"A社",
     "resolution_date":"2024-01-01","period_start":"2024-01-01",
     "period_end":"2024-12-31","actual_asof":"2024-03-31",
     "pitr_ready":"false","price_join_ready":"false","backtest_allowed":"false"},
    {"program_id":"P2","company_code":"56780","company_name":"B社",
     "resolution_date":"2025-01-01","period_start":"2025-01-01",
     "period_end":"2025-12-31","actual_asof":"",
     "pitr_ready":"false","price_join_ready":"false","backtest_allowed":"false"},
    {"program_id":"P3","detail_registry_program_id":"P3-1234",
     "canonical_key":"12340|2024-04-01","company_code":"1234","company_name":"D社",
     "resolution_date":"2024-04-01","period_start":"2024-04-01",
     "period_end":"2024-12-31","actual_asof":"2024-06-30",
     "pitr_ready":"false","price_join_ready":"false","backtest_allowed":"false"},
]
events = [
    {"id":"1001","company_code":"12340","company_name":"A社",
     "publication_datetime":"2024-02-01 10:00:00","canonical_program_id":"P1",
     "program_link_state_v3":"DOCUMENTED_EXACT","event_admission_state":"ACTUAL_CANDIDATE"},
    {"id":"1002","company_code":"12340","company_name":"A社",
     "publication_datetime":"2023-12-01 10:00:00","canonical_program_id":"",
     "program_link_state_v3":"UNLINKED_NO_PROGRAM","event_admission_state":"REVIEW_REQUIRED"},
    {"id":"1003","company_code":"99990","company_name":"C社",
     "publication_datetime":"2024-02-01 10:00:00","canonical_program_id":"",
     "program_link_state_v3":"UNLINKED_NO_PROGRAM","event_admission_state":"EXCLUDED"},
    {"id":"1004","company_code":"12340","company_name":"A社",
     "publication_datetime":"2024-04-01 10:00:00","canonical_program_id":"MISSING",
     "program_link_state_v3":"DOCUMENTED_EXACT","event_admission_state":"ACTUAL_CANDIDATE"},
    {"id":"1005","company_code":"12340","company_name":"D社",
     "publication_datetime":"2024-05-01 10:00:00","canonical_program_id":"P3",
     "program_link_state_v3":"DOCUMENTED_EXACT","event_admission_state":"ACTUAL_CANDIDATE"},
]
monthly = [
    {"program_id":"P1","company_code":"1234","reporting_period":"2024-02",
     "source_disclosure_id":"1001","continuity_status_v3":"PASS",
     "source_reconciliation_required":"false"},
    {"program_id":"P1","company_code":"1234","reporting_period":"2024-03",
     "source_disclosure_id":"9999","continuity_status_v3":"FIRST_SNAPSHOT",
     "source_reconciliation_required":"true"},
    {"program_id":"P3-1234","canonical_program_key":"12340|2024-04-01",
     "company_code":"12340","reporting_period":"2024-05",
     "source_disclosure_id":"1005","continuity_status_v3":"PASS",
     "source_reconciliation_required":"false"},
    {"program_id":"UNRECOGNIZED-ALIAS","canonical_program_key":"12340|2024-04-01",
     "company_code":"1234","reporting_period":"2024-06",
     "source_disclosure_id":"9998","continuity_status_v3":"PASS",
     "source_reconciliation_required":"true"},
]

links, months, programs, summary = mod.audit(master, events, monthly)
by_event = {r["disclosure_id"]:r for r in links}
by_month = {r["source_disclosure_id"]:r for r in months}

assert summary["program_master_rows"] == 3
assert summary["disclosure_event_rows"] == 5
assert summary["linked_event_rows"] == 3
assert summary["validated_linked_event_rows"] == 2
assert summary["unlinked_event_rows"] == 2
assert summary["linked_unique_programs"] == 2
assert summary["declared_linked_unique_programs"] == 3
assert summary["link_audit_status_counts"]["LINKED_VALIDATED"] == 2
assert summary["link_audit_status_counts"]["HOLD_MISSING_PROGRAM"] == 1
assert summary["link_audit_status_counts"]["UNLINKED_RETAINED"] == 2
assert by_event["1001"]["final_actuals_future_to_event"] == "true"
assert by_event["1002"]["unlinked_reason"] == "same_issuer_but_no_matching_program_period"
assert by_event["1003"]["unlinked_reason"] == "no_program_master_for_issuer"
assert by_month["1001"]["monthly_link_audit_status"] == "MONTHLY_LINK_VALIDATED"
assert by_month["9999"]["monthly_link_audit_status"] == "SOURCE_EVENT_NOT_IN_31_ROW_SAMPLE"
assert by_month["1005"]["monthly_link_audit_status"] == "MONTHLY_LINK_VALIDATED"
assert by_month["1005"]["canonical_program_id"] == "P3"
assert by_month["1005"]["program_alias_resolved"] == "true"
assert by_month["9998"]["monthly_link_audit_status"] == "SOURCE_EVENT_NOT_IN_31_ROW_SAMPLE"
assert by_month["9998"]["canonical_program_id"] == "P3"
assert summary["monthly_source_reconciliation_rows"] == 2
assert summary["monthly_link_audit_status_counts"]["MONTHLY_LINK_VALIDATED"] == 2
assert summary["monthly_link_audit_status_counts"]["SOURCE_EVENT_NOT_IN_31_ROW_SAMPLE"] == 2
programs_by_id = {r["program_id"]: r for r in programs}
assert programs_by_id["P3"]["monthly_rows"] == 2
assert programs_by_id["P3"]["monthly_source_hold_rows"] == 1
assert summary["programs_backtest_allowed"] == 0

# Company-code-only matching must never create a program link.
bad = [dict(events[1], program_link_state_v3="DOCUMENTED_EXACT")]
bad_links, _, _, _ = mod.audit(master, bad, [])
assert bad_links[0]["link_audit_status"] == "HOLD_LINK_STATE_MISMATCH"

print("PASS: explicit links, issuer/date checks, future-master flag, monthly source joins and fail-closed unlinked state")
