import csv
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
 {"disclosure_id":"R2","company_code":"75090","publication_datetime":"2022-06-06T16:30:00","event_type":"buyback_resolution"},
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

# Actual title/date patterns observed in the full TDnet metadata universe:
# Yoshicon (5280): four resolution cycles, each closed by a market-buyback completion notice.
yoshicon = mod.link_programs([
 {"disclosure_id":"846121","company_code":"52800","publication_datetime":"2022-04-28T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"859498","company_code":"52800","publication_datetime":"2022-06-01T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付けに関するお知らせ"},
 {"disclosure_id":"918459","company_code":"52800","publication_datetime":"2023-04-03T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け及び取得終了に関するお知らせ"},
 {"disclosure_id":"1003093","company_code":"52800","publication_datetime":"2024-05-02T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"1036228","company_code":"52800","publication_datetime":"2024-09-02T17:00:00","event_type":"tostnet_announcement","title":"ToSTNeT-3による自己株式の買付けに関するお知らせ"},
 {"disclosure_id":"1036265","company_code":"52800","publication_datetime":"2024-09-03T09:50:00","event_type":"tostnet_result","title":"ToSTNeT-3による自己株式の取得結果に関するお知らせ"},
 {"disclosure_id":"1079743","company_code":"52800","publication_datetime":"2025-03-21T19:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け及び取得終了に関するお知らせ"},
 {"disclosure_id":"1090806","company_code":"52800","publication_datetime":"2025-05-09T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"1236235","company_code":"52800","publication_datetime":"2026-04-01T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け及び取得終了に関するお知らせ"},
 {"disclosure_id":"1243529","company_code":"52800","publication_datetime":"2026-04-30T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"1253291","company_code":"52800","publication_datetime":"2026-05-15T16:20:00","event_type":"tostnet_announcement","title":"ToSTNeT-3による自己株式の買付けに関するお知らせ"},
 {"disclosure_id":"1253500","company_code":"52800","publication_datetime":"2026-05-18T09:40:00","event_type":"tostnet_result","title":"ToSTNeT-3による自己株式の取得結果に関するお知らせ"},
 {"disclosure_id":"1256942","company_code":"52800","publication_datetime":"2026-06-01T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付けに関するお知らせ"},
])
y_byid={r["disclosure_id"]:r for r in yoshicon}
assert len({r["program_id"] for r in yoshicon if r["event_type"]=="buyback_resolution"})==4
assert y_byid["846121"]["program_id"]==y_byid["859498"]["program_id"]==y_byid["918459"]["program_id"]
assert y_byid["1003093"]["program_id"]==y_byid["1036228"]["program_id"]==y_byid["1036265"]["program_id"]==y_byid["1079743"]["program_id"]
assert y_byid["1090806"]["program_id"]==y_byid["1236235"]["program_id"]
assert y_byid["1243529"]["program_id"]==y_byid["1253291"]["program_id"]==y_byid["1253500"]["program_id"]==y_byid["1256942"]["program_id"]
assert all(r["program_link_review_required"] for r in yoshicon if r["event_type"]!="buyback_resolution")

# IA Group (7509): one resolution, monthly updates, ToSTNeT purchase/result, then completion.
ia = mod.link_programs([
 {"disclosure_id":"853003","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution"},
 {"disclosure_id":"859603","company_code":"75090","publication_datetime":"2022-06-02T10:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け取得状況に関するお知らせ"},
 {"disclosure_id":"860071","company_code":"75090","publication_datetime":"2022-06-06T16:30:00","event_type":"tostnet_announcement","title":"ToSTNeT-3による自己株式の買付けに関するお知らせ"},
 {"disclosure_id":"860100","company_code":"75090","publication_datetime":"2022-06-07T10:00:00","event_type":"tostnet_result","title":"ToSTNeT-3による自己株式の取得結果に関するお知らせ"},
 {"disclosure_id":"865173","company_code":"75090","publication_datetime":"2022-07-04T10:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け取得状況に関するお知らせ"},
 {"disclosure_id":"881712","company_code":"75090","publication_datetime":"2022-10-03T10:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け取得状況及び取得終了に関するお知らせ"},
 {"disclosure_id":"1100304","company_code":"75090","publication_datetime":"2025-05-13T15:45:00","event_type":"treasury_share_disposal","title":"社員持株会を通じた特別奨励金スキームに伴う自己株式処分"},
])
ia_byid={r["disclosure_id"]:r for r in ia}
assert len({r["program_id"] for r in ia if r["event_type"]=="buyback_resolution"})==1
assert ia_byid["853003"]["program_id"]==ia_byid["859603"]["program_id"]==ia_byid["860071"]["program_id"]==ia_byid["860100"]["program_id"]==ia_byid["865173"]["program_id"]==ia_byid["881712"]["program_id"]
assert ia_byid["1100304"]["program_id"] is None
print("PASS: observed Yoshicon 4-cycle and IA Group 1-cycle program linkage")


# Source-reviewed registry is authoritative for exact anchors, completion IDs and in-period child events.
registry = [
 {"program_id":"P1","company_code":"52800","resolution_disclosure_id":"R1","completion_disclosure_id":"C1",
  "period_start":"2025-05-12","period_end":"2026-03-31","source_level":"issuer PDF"},
 {"program_id":"P2","company_code":"52800","resolution_disclosure_id":"R2","completion_disclosure_id":"",
  "period_start":"2026-05-01","period_end":"2027-03-31","source_level":"issuer PDF"},
 {"program_id":"P3","company_code":"75090","resolution_disclosure_id":"IA-R","completion_disclosure_id":"",
  "period_start":"","period_end":"","source_level":"provisional_metadata_link_only"},
]
registered = mod.link_programs([
 {"disclosure_id":"R1","company_code":"52800","publication_datetime":"2025-05-09T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M1","company_code":"52800","publication_datetime":"2025-12-02T15:30:00","event_type":"tostnet_result"},
 {"disclosure_id":"C1","company_code":"52800","publication_datetime":"2026-04-01T15:30:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け及び取得終了に関するお知らせ"},
 {"disclosure_id":"R2","company_code":"52800","publication_datetime":"2026-04-30T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M2","company_code":"52800","publication_datetime":"2026-11-02T15:30:00","event_type":"market_buyback_status_or_result"},
 {"disclosure_id":"IA-R","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution"},
], registry=registry)
regby={r["disclosure_id"]:r for r in registered}
assert regby["R1"]["program_id"]=="P1" and regby["R1"]["link_confidence"]=="high"
assert regby["M1"]["program_id"]=="P1" and regby["M1"]["link_method"]=="verified_registry_period_match"
assert regby["C1"]["program_id"]=="P1" and regby["C1"]["program_closure_signal"] is True
assert regby["R2"]["program_id"]=="P2"
assert regby["M2"]["program_id"]=="P2"
assert regby["IA-R"]["program_id"]=="P3" and regby["IA-R"]["link_confidence"]=="low"
print("PASS: source-reviewed registry identity, period matching, closure and provisional status")
# Tokyo Marine-style parallel programs: monthly notices explicitly name their
# governing board resolution date. The linker must not confuse the two programs.
tokyo_registry = [
 {"program_id":"TM-20260323","company_code":"8766","resolution_disclosure_id":"1233589",
  "resolution_date":"2026-03-23","period_start":"2026-03-24","period_end":"2026-08-31",
  "source_level":"issuer PDF"},
 {"program_id":"TM-20260520","company_code":"8766","resolution_disclosure_id":"1254349",
  "resolution_date":"2026-05-20","period_start":"2026-05-21","period_end":"2026-12-31",
  "source_level":"issuer PDF"},
]
tokyo = mod.link_programs([
 {"disclosure_id":"R1","company_code":"87660","publication_datetime":"2026-03-23T15:45:00","event_type":"buyback_resolution"},
 {"disclosure_id":"R2","company_code":"87660","publication_datetime":"2026-05-20T16:00:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M1","company_code":"87660","publication_datetime":"2026-07-07T11:00:00","event_type":"market_buyback_status_or_result",
  "title":"自己株式の取得状況に関するお知らせ（2026年3月23日開催の取締役会決議分）"},
 {"disclosure_id":"M2","company_code":"87660","publication_datetime":"2026-07-07T11:00:00","event_type":"market_buyback_status_or_result",
  "title":"自己株式の取得状況に関するお知らせ（2026年5月20日開催の取締役会決議分）"},
], registry=tokyo_registry)
tm={x["disclosure_id"]:x for x in tokyo}
assert tm["M1"]["program_id"]=="TM-20260323"
assert tm["M2"]["program_id"]=="TM-20260520"
assert tm["M1"]["link_method"]=="explicit_resolution_date_in_title"
assert tm["M2"]["link_method"]=="explicit_resolution_date_in_title"
assert tm["M1"]["program_link_review_required"] is True
assert tm["M2"]["program_link_review_required"] is True


# Registry matching normalizes 4-digit listed codes to the 5-digit TDnet code form.
code_registry = [
 {"program_id":"Y1","company_code":"5280","resolution_disclosure_id":"R1",
  "completion_disclosure_id":"C1","period_start":"2025-05-12","period_end":"2026-03-31",
  "source_level":"issuer PDF"},
]
code_rows = mod.link_programs([
 {"disclosure_id":"R1","company_code":"52800","publication_datetime":"2025-05-09T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M1","company_code":"52800","publication_datetime":"2025-12-02T15:30:00","event_type":"market_buyback_status_or_result"},
 {"disclosure_id":"X1","company_code":"52800","publication_datetime":"2025-12-03T15:30:00","event_type":"other_or_review_required"},
], registry=code_registry)
code_byid={r["disclosure_id"]:r for r in code_rows}
assert code_byid["R1"]["program_id"]=="Y1"
assert code_byid["M1"]["program_id"]=="Y1"
assert code_byid["X1"]["program_id"] is None and code_byid["X1"]["link_method"]=="unlinked"
print("PASS: 4-digit/5-digit code normalization and status-only period matching")

# A program with verified resolution terms/period but unverified monthly actuals remains low-confidence.
ia_registry = [
 {"program_id":"IA1","company_code":"7509","resolution_disclosure_id":"853003",
  "completion_disclosure_id":"881712","period_start":"2022-05-16","period_end":"2022-09-30",
  "source_level":"issuer resolution page + EDINET annual report; actual_totals_unverified"},
]
ia_linked = mod.link_programs([
 {"disclosure_id":"853003","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution"},
 {"disclosure_id":"859603","company_code":"75090","publication_datetime":"2022-06-02T10:00:00","event_type":"market_buyback_status_or_result"},
 {"disclosure_id":"860071","company_code":"75090","publication_datetime":"2022-06-06T16:30:00","event_type":"tostnet_announcement"},
 {"disclosure_id":"860100","company_code":"75090","publication_datetime":"2022-06-07T10:00:00","event_type":"tostnet_result"},
 {"disclosure_id":"881712","company_code":"75090","publication_datetime":"2022-10-03T10:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の市場買付け取得状況及び取得終了に関するお知らせ"},
], registry=ia_registry)
ia_byid={r["disclosure_id"]:r for r in ia_linked}
assert ia_byid["853003"]["program_id"]=="IA1"
for did in ["859603","860071","860100"]:
    assert ia_byid[did]["program_id"]=="IA1"
    assert ia_byid[did]["link_confidence"]=="low" and ia_byid[did]["program_link_review_required"] is True
assert ia_byid["881712"]["program_id"]=="IA1" and ia_byid["881712"]["program_closure_signal"] is True
print("PASS: IA Group verified terms with unverified monthly actuals remain review-required")

# The committed IA Group registry row explicitly marks monthly actual totals as unverified.
import csv as _csv
with open("data/verified_buyback_program_registry_yoshicon_ia.csv", encoding="utf-8", newline="") as _f:
    _registry_rows=list(_csv.DictReader(_f))
_ia=next(r for r in _registry_rows if r["company_code"]=="7509")
assert "actual_amount_unverified" in _ia["source_level"]
assert _ia["limit_shares"]=="20000" and _ia["limit_amount_yen"]=="80000000"
assert _ia["period_start"]=="2022-05-16" and _ia["period_end"]=="2022-09-30"
assert _ia["actual_shares"]=="19400" and _ia["actual_amount_yen"]==""
assert "actual_amount_unverified" in _ia["source_level"]
print("PASS: IA registry preserves verified terms and leaves actual totals blank")

assert _ia["actual_asof"]=="2022-09-30"
print("PASS: independently verified share-count date is retained while amount remains unknown")

# Actual Tokyo Marine 2026 parallel programs from the reviewed registry.
with open("data/verified_buyback_program_registry_yoshicon_ia.csv", encoding="utf-8-sig", newline="") as f:
    actual_registry=list(_csv.DictReader(f))
tm_records=[
 {"disclosure_id":"1233589","company_code":"87660","publication_datetime":"2026-03-23T15:45:00","event_type":"buyback_resolution"},
 {"disclosure_id":"1244565","company_code":"87660","publication_datetime":"2026-05-08T11:00:00","event_type":"market_buyback_status_or_result","explicit_program_id":"BBP-TM-20260323-8766"},
 {"disclosure_id":"1254349","company_code":"87660","publication_datetime":"2026-05-20T16:00:00","event_type":"buyback_resolution"},
 {"disclosure_id":"1257660","company_code":"87660","publication_datetime":"2026-06-05T11:00:00","event_type":"market_buyback_status_or_result","explicit_program_id":"BBP-TM-20260323-8766"},
 {"disclosure_id":"1257874","company_code":"87660","publication_datetime":"2026-06-05T17:00:00","event_type":"market_buyback_status_or_result","explicit_program_id":"BBP-TM-20260520-8766"},
 {"disclosure_id":"1263996","company_code":"87660","publication_datetime":"2026-07-07T11:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の取得状況に関するお知らせ（2026年3月23日開催の取締役会決議分）"},
 {"disclosure_id":"1263995","company_code":"87660","publication_datetime":"2026-07-07T11:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の取得状況に関するお知らせ（2026年5月20日開催の取締役会決議分）"},
 {"disclosure_id":"1270147","company_code":"87660","publication_datetime":"2026-08-04T11:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の取得状況および取得終了に関するお知らせ（2026年3月23日開催の取締役会決議分）"},
 {"disclosure_id":"1296791","company_code":"87660","publication_datetime":"2026-11-17T11:00:00","event_type":"market_buyback_status_or_result","title":"自己株式の取得状況および取得終了に関するお知らせ（2026年5月20日開催の取締役会決議分）"},
]
tm_linked=mod.link_programs(tm_records, registry=actual_registry)
tm_byid={r["disclosure_id"]:r for r in tm_linked}
assert tm_byid["1233589"]["program_id"]=="BBP-TM-20260323-8766"
assert tm_byid["1244565"]["program_id"]=="BBP-TM-20260323-8766"
assert tm_byid["1257660"]["program_id"]=="BBP-TM-20260323-8766"
assert tm_byid["1254349"]["program_id"]=="BBP-TM-20260520-8766"
assert tm_byid["1257874"]["program_id"]=="BBP-TM-20260520-8766"
assert tm_byid["1263996"]["program_id"]=="BBP-TM-20260323-8766"
assert tm_byid["1263995"]["program_id"]=="BBP-TM-20260520-8766"
assert tm_byid["1270147"]["program_id"]=="BBP-TM-20260323-8766"
assert tm_byid["1296791"]["program_id"]=="BBP-TM-20260520-8766"
assert tm_byid["1270147"]["program_closure_signal"] is True
assert tm_byid["1296791"]["program_closure_signal"] is True
print("PASS: Tokyo Marine actual parallel resolutions, body/title links and separate completions")


# 4-digit and 5-digit issuer code variants must share one normalized event stream.
mixed_codes = mod.link_programs([
 {"disclosure_id":"R4","company_code":"1234","publication_datetime":"2026-01-05T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"M4","company_code":"12340","publication_datetime":"2026-02-02T15:30:00","event_type":"market_buyback_status_or_result"},
])
mixed={r["disclosure_id"]:r for r in mixed_codes}
assert mixed["R4"]["program_id"] == mixed["M4"]["program_id"]
assert mixed["M4"]["link_method"] == "latest_active_resolution_heuristic"
assert mixed["M4"]["link_confidence"] == "low"
assert mixed["M4"]["program_link_review_required"] is True

# Missing issuer codes are isolated and cannot create synthetic program IDs.
missing_codes = mod.link_programs([
 {"disclosure_id":"RM1","company_code":"","publication_datetime":"2026-01-05T15:30:00","event_type":"buyback_resolution"},
 {"disclosure_id":"MM1","company_code":"","publication_datetime":"2026-02-02T15:30:00","event_type":"market_buyback_status_or_result"},
])
assert len(missing_codes) == 2
assert all(r["program_id"] is None for r in missing_codes)
assert all(r["link_method"] == "missing_company_code" for r in missing_codes)
print("PASS: normalized 4/5-digit issuer grouping and missing-code fail-closed behavior")


# Explicit IDs are high-confidence only when they resolve to exactly one registry
# program and the issuer code agrees.
explicit_registry = [
 {"program_id":"P-EXPLICIT","company_code":"1234","resolution_date":"2026-01-05",
  "period_start":"2026-01-06","period_end":"2026-12-31","source_level":"issuer PDF"}
]
explicit_rows = mod.link_programs([
 {"disclosure_id":"E1","company_code":"12340","publication_datetime":"2026-02-01T15:30:00",
  "event_type":"market_buyback_status_or_result","explicit_program_id":"P-EXPLICIT"},
 {"disclosure_id":"E2","company_code":"56780","publication_datetime":"2026-02-01T15:30:00",
  "event_type":"market_buyback_status_or_result","explicit_program_id":"P-EXPLICIT"},
 {"disclosure_id":"E3","company_code":"12340","publication_datetime":"2026-02-01T15:30:00",
  "event_type":"market_buyback_status_or_result","explicit_program_id":"P-MISSING"},
], registry=explicit_registry)
explicit_byid={r["disclosure_id"]:r for r in explicit_rows}
assert explicit_byid["E1"]["program_id"]=="P-EXPLICIT"
assert explicit_byid["E1"]["link_method"]=="explicit_reference_registry_validated"
assert explicit_byid["E1"]["program_link_review_required"] is False
assert explicit_byid["E2"]["program_id"] is None
assert explicit_byid["E2"]["candidate_program_id"]=="P-EXPLICIT"
assert explicit_byid["E2"]["link_method"]=="explicit_reference_company_code_mismatch"
assert explicit_byid["E2"]["program_link_review_required"] is True
assert explicit_byid["E3"]["program_id"] is None
assert explicit_byid["E3"]["link_method"]=="explicit_reference_missing_or_ambiguous_registry_program"
assert explicit_byid["E3"]["program_link_review_required"] is True

_unverified_explicit = mod.link_programs([
 {"disclosure_id":"E4","company_code":"12340","publication_datetime":"2026-02-01T15:30:00",
  "event_type":"market_buyback_status_or_result","explicit_program_id":"P-EXPLICIT"}
])
assert _unverified_explicit[0]["program_id"]=="P-EXPLICIT"
assert _unverified_explicit[0]["link_method"]=="explicit_reference_without_registry_review"
assert _unverified_explicit[0]["link_confidence"]=="medium"
assert _unverified_explicit[0]["program_link_review_required"] is True
print("PASS: explicit program references validated against registry identity, issuer code and evidence status")


# The committed IA Group registry has verified share counts but an explicitly
# unverified actual amount. All linked status events must remain low-confidence.
with open("data/verified_buyback_program_registry_yoshicon_ia.csv", encoding="utf-8-sig", newline="") as f:
    _actual_registry = list(csv.DictReader(f))
_actual_ia = next(r for r in _actual_registry if r["company_code"] == "7509")
_actual_ia_links = mod.link_programs([
    {"disclosure_id":"853003","company_code":"75090","publication_datetime":"2022-05-13T15:15:00","event_type":"buyback_resolution","explicit_program_id":_actual_ia["program_id"]},
    {"disclosure_id":"859603","company_code":"75090","publication_datetime":"2022-06-02T10:00:00","event_type":"market_buyback_status_or_result"},
], registry=[_actual_ia])
_actual_ia_byid = {r["disclosure_id"]:r for r in _actual_ia_links}
assert _actual_ia_byid["853003"]["link_confidence"] == "low"
assert _actual_ia_byid["853003"]["link_method"] == "explicit_reference_registry_validated_provisional"
assert _actual_ia_byid["853003"]["program_link_review_required"] is True
assert _actual_ia_byid["859603"]["link_confidence"] == "low"
assert _actual_ia_byid["859603"]["program_link_review_required"] is True
print("PASS: actual_amount_unverified registry evidence cannot be promoted to high-confidence linkage")


# Full-universe PIT vocabulary: title-only resolution is provisional, while
# tender-offer result and monthly notices attach to the same candidate program.
kddi = mod.link_programs([
 {"disclosure_id":"K1","company_code":"94330","publication_datetime":"2026-05-12T15:30:00","event_type":"resolution_candidate","title":"自己株式の取得及び自己株式の公開買付けに関するお知らせ"},
 {"disclosure_id":"K2","company_code":"94330","publication_datetime":"2026-06-10T15:30:00","event_type":"tender_offer_result","title":"自己株式の公開買付けの結果に関するお知らせ"},
 {"disclosure_id":"K3","company_code":"94330","publication_datetime":"2026-06-30T15:30:00","event_type":"monthly_status_candidate","title":"自己株式の取得状況に関するお知らせ"},
 {"disclosure_id":"K4","company_code":"94330","publication_datetime":"2026-11-13T15:30:00","event_type":"monthly_status_candidate","title":"自己株式の取得状況及び取得終了に関するお知らせ"},
])
kddi_byid={r["disclosure_id"]:r for r in kddi}
assert kddi_byid["K1"]["link_method"]=="title_candidate_resolution_anchor"
assert kddi_byid["K1"]["link_confidence"]=="low"
assert kddi_byid["K1"]["program_link_review_required"] is True
assert kddi_byid["K2"]["program_id"]==kddi_byid["K1"]["program_id"]
assert kddi_byid["K2"]["relation_type"]=="program_status_or_execution"
assert kddi_byid["K2"]["link_confidence"]=="low"
assert kddi_byid["K3"]["program_id"]==kddi_byid["K1"]["program_id"]
assert kddi_byid["K4"]["program_id"]==kddi_byid["K1"]["program_id"]
assert kddi_byid["K4"]["program_closure_signal"] is True
print("PASS: title-only program anchors remain provisional; tender-offer result and monthly events link as program legs")


# Registry rows without a third-party disclosure ID can still anchor by exact
# issuer + official resolution date. Ambiguous same-day registry anchors fail closed.
date_registry = [
 {"program_id":"PDATE","company_code":"1234","resolution_date":"2026-03-10",
  "period_start":"2026-03-11","period_end":"2026-12-31","source_level":"issuer_pdf_verified"}
]
date_link = mod.link_programs([
 {"disclosure_id":"D1","company_code":"12340","publication_datetime":"2026-03-10T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"}
], registry=date_registry)[0]
assert date_link["program_id"]=="PDATE"
assert date_link["link_method"]=="verified_registry_resolution_date_match"
assert date_link["link_confidence"]=="high"
assert date_link["program_link_review_required"] is False

ambiguous_date_registry = date_registry + [
 {"program_id":"PDATE2","company_code":"12340","resolution_date":"2026-03-10",
  "period_start":"2026-03-11","period_end":"2026-12-31","source_level":"issuer_pdf_verified"}
]
ambiguous_date = mod.link_programs([
 {"disclosure_id":"D2","company_code":"12340","publication_datetime":"2026-03-10T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"}
], registry=ambiguous_date_registry)[0]
assert ambiguous_date["program_id"] is None
assert ambiguous_date["link_method"]=="ambiguous_registry_match"
assert set(ambiguous_date["candidate_program_ids"].split(";"))=={"PDATE","PDATE2"}
assert ambiguous_date["program_link_review_required"] is True

provisional_date_registry = [
 {"program_id":"PDATE3","company_code":"1234","resolution_date":"2026-03-10",
  "period_start":"2026-03-11","period_end":"2026-12-31",
  "source_level":"issuer_pdf_verified_actual_amount_unverified"}
]
provisional_date = mod.link_programs([
 {"disclosure_id":"D3","company_code":"12340","publication_datetime":"2026-03-10T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"}
], registry=provisional_date_registry)[0]
assert provisional_date["program_id"]=="PDATE3"
assert provisional_date["link_confidence"]=="low"
assert provisional_date["program_link_review_required"] is True
print("PASS: exact issuer/date registry anchors, ambiguity fail-closed, and provisional source-level confidence")


# A registry period match cannot override a newer overlapping title-only
# resolution anchor. Without an explicit decision-date reference, the status is ambiguous.
overlap_registry = [
 {"program_id":"P-OLD","company_code":"1234","resolution_disclosure_id":"R-OLD",
  "resolution_date":"2026-01-01","period_start":"2026-01-02","period_end":"2026-12-31",
  "source_level":"issuer_pdf_verified"}
]
overlap_links = mod.link_programs([
 {"disclosure_id":"R-OLD","company_code":"12340","publication_datetime":"2026-01-01T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"},
 {"disclosure_id":"R-NEW","company_code":"12340","publication_datetime":"2026-08-01T15:30:00",
  "event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定に関するお知らせ"},
 {"disclosure_id":"M-OVERLAP","company_code":"12340","publication_datetime":"2026-09-01T15:30:00",
  "event_type":"monthly_status_candidate","title":"自己株式の取得状況に関するお知らせ"},
], registry=overlap_registry)
overlap_byid={r["disclosure_id"]:r for r in overlap_links}
assert overlap_byid["R-OLD"]["program_id"]=="P-OLD"
assert overlap_byid["R-NEW"]["link_confidence"]=="low"
assert overlap_byid["M-OVERLAP"]["program_id"] is None
assert overlap_byid["M-OVERLAP"]["link_method"]=="ambiguous_registry_period_vs_active_resolution"
assert overlap_byid["M-OVERLAP"]["program_link_review_required"] is True
print("PASS: active overlapping title-only resolution prevents stale registry-period auto-link")


# Tender-offer result is a distinct program execution leg, but a period-only
# association remains low-confidence until the source body confirms the governing resolution.
tender_period_registry = [
 {"program_id":"P-TENDER","company_code":"9433","resolution_disclosure_id":"TR1",
  "resolution_date":"2026-05-12","period_start":"2026-05-13","period_end":"2027-01-31",
  "source_level":"issuer_tdnet_verified_mixed_tender_market"}
]
tender_period = mod.link_programs([
 {"disclosure_id":"TR1","company_code":"94330","publication_datetime":"2026-05-12T15:45:00",
  "event_type":"resolution_candidate","title":"自己株式の取得及び自己株式の公開買付けに関するお知らせ"},
 {"disclosure_id":"TRESULT","company_code":"94330","publication_datetime":"2026-06-10T13:30:00",
  "event_type":"tender_offer_result","title":"自己株式の公開買付けの結果に関するお知らせ"},
], registry=tender_period_registry)
tender_byid={r["disclosure_id"]:r for r in tender_period}
assert tender_byid["TRESULT"]["program_id"]=="P-TENDER"
assert tender_byid["TRESULT"]["link_method"]=="verified_registry_period_match_tender_offer_review"
assert tender_byid["TRESULT"]["link_confidence"]=="low"
assert tender_byid["TRESULT"]["program_link_review_required"] is True
print("PASS: tender-offer result remains review-required on period-only program linkage")


# Monthly source rows can be linked through an exact canonical issuer|resolution-date
# key even when legacy input program IDs differ from canonical registry IDs.
# Parallel Tokyo Marine programs must remain separate; source reconciliation holds
# must propagate into the resulting link confidence.
_monthly_key_registry = [
 {"program_id":"BBP-TM-20260323","company_code":"8766","resolution_date":"2026-03-23",
  "period_start":"2026-04-01","period_end":"2026-09-18","source_level":"issuer TDnet + monthly TDnet"},
 {"program_id":"BBP-TM-20260520","company_code":"8766","resolution_date":"2026-05-20",
  "period_start":"2026-05-21","period_end":"2026-12-23",
  "source_level":"issuer TDnet; source_reconciliation_required: EDINET monthly discrepancy"}
]
_monthly_key_rows = [
 {"disclosure_id":"1244565","company_code":"87660","publication_datetime":"2026-05-08T11:00:00",
  "title":"自己株式の取得状況に関するお知らせ","event_type":"monthly_status_candidate",
  "canonical_program_key":"87660|2026-03-23","resolved_canonical_program_id":"BBP-TM-20260323",
  "source_reconciliation_required":"false"},
 {"disclosure_id":"1257874","company_code":"87660","publication_datetime":"2026-06-05T17:00:00",
  "title":"自己株式の取得状況に関するお知らせ（2026年5月20日開催の取締役会決議分）",
  "event_type":"monthly_status_candidate","canonical_program_key":"87660|2026-05-20",
  "resolved_canonical_program_id":"BBP-TM-20260520","source_reconciliation_required":"false"},
 {"disclosure_id":"1290099","company_code":"87660","publication_datetime":"2026-11-06T11:00:00",
  "title":"自己株式の取得状況に関するお知らせ","event_type":"monthly_status_candidate",
  "canonical_program_key":"87660|2026-05-20","resolved_canonical_program_id":"BBP-TM-20260520",
  "source_reconciliation_required":"true"}
]
_monthly_key_links = mod.link_programs(_monthly_key_rows, registry=_monthly_key_registry)
_monthly_key_byid = {r["disclosure_id"]:r for r in _monthly_key_links}
assert _monthly_key_byid["1244565"]["program_id"]=="BBP-TM-20260323"
assert _monthly_key_byid["1244565"]["link_method"]=="canonical_issuer_resolution_key_match"
assert _monthly_key_byid["1244565"]["link_confidence"]=="medium"
assert _monthly_key_byid["1257874"]["program_id"]=="BBP-TM-20260520"
assert _monthly_key_byid["1257874"]["link_method"]=="canonical_issuer_resolution_key_match"
assert _monthly_key_byid["1257874"]["link_confidence"]=="medium"
assert _monthly_key_byid["1290099"]["program_id"]=="BBP-TM-20260520"
assert _monthly_key_byid["1290099"]["link_confidence"]=="low"
assert _monthly_key_byid["1290099"]["program_link_review_required"] is True
print("PASS: exact canonical-key linkage for overlapping issuer programs and source-reconciliation confidence propagation")


# The 21-row canonical cross-company registry uses source_status (not source_level).
# The linker must preserve evidence-quality flags from that schema as well.
with open("data/cross_company_verified_program_registry_20261219.csv", encoding="utf-8-sig", newline="") as f:
    _cross_registry = list(csv.DictReader(f))
_cross_ia = next(r for r in _cross_registry if r["company_code"]=="7509")
_cross_tm = next(r for r in _cross_registry if r["program_id"]=="BBP-TM-20260520")
_cross_links = mod.link_programs([
 {"disclosure_id":"IA-RES","company_code":"75090","publication_datetime":"2022-05-13T15:15:00",
  "event_type":"buyback_resolution"},
 {"disclosure_id":"TM-MON","company_code":"87660","publication_datetime":"2026-06-05T17:00:00",
  "event_type":"monthly_status_candidate","canonical_program_key":"87660|2026-05-20",
  "source_reconciliation_required":"false"},
 {"disclosure_id":"TM-MON-HOLD","company_code":"87660","publication_datetime":"2026-11-06T11:00:00",
  "event_type":"monthly_status_candidate","canonical_program_key":"87660|2026-05-20",
  "source_reconciliation_required":"true"},
], registry=_cross_registry)
_cross_byid={r["disclosure_id"]:r for r in _cross_links}
assert _cross_byid["IA-RES"]["program_id"]==_cross_ia["program_id"]
assert _cross_byid["IA-RES"]["link_confidence"]=="low"
assert _cross_byid["IA-RES"]["program_link_review_required"] is True
assert _cross_byid["TM-MON"]["program_id"]==_cross_tm["program_id"]
assert _cross_byid["TM-MON"]["link_confidence"]=="medium"
assert _cross_byid["TM-MON-HOLD"]["program_id"]==_cross_tm["program_id"]
assert _cross_byid["TM-MON-HOLD"]["link_confidence"]=="low"
assert _cross_byid["TM-MON-HOLD"]["program_link_review_required"] is True
print("PASS: 21-row canonical registry source_status is consumed; unverified amount and row-level reconciliation holds propagate correctly")
