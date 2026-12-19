import importlib.util

spec = importlib.util.spec_from_file_location("linker", "scripts/link_buyback_programs.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Yo-shi-con style: one resolution, multiple monthly status notices, then close.
rows = [
 {"disclosure_id":"R1","company_code":"52800","publication_datetime":"2026-04-30T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M1","company_code":"52800","publication_datetime":"2026-06-01T15:30:00","event_type":"market_buyback_status_or_result"},
 {"disclosure_id":"M2","company_code":"52800","publication_datetime":"2026-07-01T15:30:00","event_type":"market_buyback_status_or_result"},
 {"disclosure_id":"C1","company_code":"52800","publication_datetime":"2026-08-03T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け及び取得終了に関するお知らせ"},
 {"disclosure_id":"R2","company_code":"52800","publication_datetime":"2026-09-01T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M3","company_code":"52800","publication_datetime":"2026-10-01T15:30:00","event_type":"market_buyback_status_or_result"},
]
out = mod.link_programs(rows)
byid={r["disclosure_id"]:r for r in out}
assert byid["R1"]["program_id"] == byid["M1"]["program_id"] == byid["M2"]["program_id"] == byid["C1"]["program_id"]
assert byid["R2"]["program_id"] != byid["R1"]["program_id"]
assert byid["M3"]["program_id"] == byid["R2"]["program_id"]
assert byid["M1"]["link_confidence"] == "low" and byid["M1"]["program_link_review_required"] is True
assert byid["C1"]["program_closure_signal"] is True

# ToSTNeT announcement/result are transaction legs under the active issuer program,
# not separate resolution anchors.
tost = mod.link_programs([
 {"disclosure_id":"R1","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution"},
 {"disclosure_id":"T1","company_code":"75090","publication_datetime":"2022-06-06T16:30:00","event_type":"tostnet_announcement"},
 {"disclosure_id":"T2","company_code":"75090","publication_datetime":"2022-06-07T10:00:00","event_type":"tostnet_result"},
 {"disclosure_id":"M1","company_code":"75090","publication_datetime":"2022-07-04T10:00:00","event_type":"market_buyback_status_or_result"},
])
tost_byid={r["disclosure_id"]:r for r in tost}
assert tost_byid["R1"]["program_id"] == tost_byid["T1"]["program_id"] == tost_byid["T2"]["program_id"] == tost_byid["M1"]["program_id"]
assert tost_byid["T1"]["relation_type"] == "program_status_or_execution"

# Same issuer, overlapping decisions: status must be ambiguous, never guessed.
overlap = mod.link_programs([
 {"disclosure_id":"R1","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution"},
 {"disclosure_id":"R2","company_code":"75090","publication_datetime":"2022-06-06T16:30:00","event_type":"tostnet_announcement"},
 {"disclosure_id":"M1","company_code":"75090","publication_datetime":"2022-07-04T10:00:00","event_type":"market_buyback_status_or_result"},
])
m=next(x for x in overlap if x["disclosure_id"]=="M1")
assert m["program_id"] is None and m["link_method"]=="ambiguous_multiple_active_resolutions"
assert m["program_link_review_required"] is True

# Shareholder application and preferred-share redemption must not join common-share buyback programs.
excluded = mod.link_programs([
 {"disclosure_id":"A1","company_code":"75090","publication_datetime":"2022-07-05T10:00:00","event_type":"shareholder_tender_offer_application"},
 {"disclosure_id":"P1","company_code":"85590","publication_datetime":"2026-01-01T10:00:00","event_type":"preferred_share_redemption"},
])
assert all(x["program_id"] is None and x["link_method"]=="excluded_event_type" for x in excluded)
print("PASS: monthly program linkage, completion, overlap ambiguity, excluded events")
