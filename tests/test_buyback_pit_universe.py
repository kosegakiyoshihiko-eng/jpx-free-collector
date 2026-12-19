import csv
import importlib.util
import tempfile
from pathlib import Path

spec=importlib.util.spec_from_file_location("pit","scripts/build_buyback_pit_universe.py")
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

rows=[
 ["a0","2026-01-01 15:00:00","1111","A社","自己株式の取得状況に関するお知らせ","u0"],
 ["a1","2026-01-05 15:00:00","11110","A社","自己株式の取得に係る事項の決定に関するお知らせ","u1"],
 ["a2","2026-02-02 15:00:00","11110","A社","自己株式の取得状況に関するお知らせ","u2"],
 ["a3","2026-03-02 15:00:00","11110","A新社","自己株式の取得状況に関するお知らせ","u3"],
 ["b1","2026-01-05 15:00:00","22220","B社","自己株式の取得に係る事項の決定に関するお知らせ","u4"],
 ["b2","2026-02-02 15:00:00","22220","B社","自己株式の取得状況に関するお知らせ","u5"],
 ["c1","2026-01-05 15:00:00","33330","C社","自己株式の取得に係る事項の決定に関するお知らせ","u6"],
 ["c2","2026-02-02 15:00:00","33330","C社","ToSTNeT-3による自己株式の買付けに関するお知らせ","u7"],
 ["c3","2026-02-03 15:00:00","33330","C社","ToSTNeT-3による自己株式の取得結果に関するお知らせ","u8"],
 ["d1","2026-01-10 15:00:00","44440","D社","自己株式の取得に係る事項の決定に関するお知らせ","u9"],
 ["d2","2026-02-10 15:00:00","44440","D社","自己株式の取得状況に関するお知らせ","u10"],
 ["d3","2026-04-10 15:00:00","44440","D社","自己株式の取得状況に関するお知らせ","u11"],
 ["947992","2023-08-04 14:30:00","90720","ニッコンＨＤ","自己株取得に係る事項の決定に関するお知らせ","u12"],
 ["1020511","2024-06-27 15:40:00","93630","大運","自己株取得に係る事項の決定に関するお知らせ","u13"],
 ["1086452","2025-04-23 15:30:00","37600","ケイブ","自己株取得に係る事項の決定に関するお知らせ","u14"],
 ["1253935","2026-05-19 15:30:00","72130","レシップＨＤ","自己株取得に係る事項の決定に関するお知らせ","u15"],
 ["ry1","2024-05-10 13:00:00","83990","琉球銀行","自己株式（普通株式）取得にかかる事項の決定に関するお知らせ","u16"],
 ["ry2","2024-05-24 13:00:00","83990","琉球銀行","自己株式（普通株式）の取得状況及び取得終了に関するお知らせ","u17"],
 ["ry3","2025-05-13 13:00:00","83990","琉球銀行","自己株式（普通株式）取得にかかる事項の決定に関するお知らせ","u18"],
 ["ry4","2025-05-30 13:00:00","83990","琉球銀行","自己株式（普通株式）の取得状況及び取得終了に関するお知らせ","u19"],
 ["k1","2026-05-12 15:30:00","94330","KDDI","自己株式の取得及び自己株式の公開買付けに関するお知らせ","u20"],
 ["k2","2026-06-10 15:30:00","94330","KDDI","自己株式の公開買付けの結果に関するお知らせ","u21"],
 ["k3","2026-06-30 15:30:00","94330","KDDI","自己株式の取得状況に関するお知らせ","u22"],
 ["k4","2026-07-06 15:30:00","94330","KDDI","自己株式の取得状況に関するお知らせ","u23"],
]
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    inp=td/"input.csv"
    with inp.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["id","publication_datetime","company_code","company_name","title","document_url"])
        w.writerows(rows)
    ev=td/"events.csv"
    el=td/"elig.csv"
    mo=td/"monthly.csv"
    result=mod.build(inp,ev,el,mo,"2026-11")
    assert result["companies_with_self_share_titles"]==11
    assert result["eligible_companies_ever_in_input"]==5
    assert result["eligible_companies_asof_cutoff_month_end"]==5
    assert result["event_rows"]==24
    assert result["event_ids_unique"] is True
    assert result["normalized_company_code_collisions"]["1111"] == ["1111", "11110"]

    with el.open(encoding="utf-8-sig",newline="") as f:
        eligibility=list(csv.DictReader(f))
    by={r["company_code"]:r for r in eligibility}
    assert by["11110"]["eligibility_trigger_disclosure_id"]=="a3"
    assert by["11110"]["monthly_status_count_at_eligibility"]=="2"
    assert by["11110"]["company_name"]=="A新社"
    assert by["11110"]["company_name_asof_timestamp"]=="2026-03-02 15:00:00"
    assert by["11110"]["eligibility_scope"]=="issuer_level_title_activity_screen_not_program_linked"
    assert by["33330"]["eligibility_trigger_disclosure_id"]=="c3"
    assert "22220" not in by
    assert by["44440"]["eligibility_trigger_disclosure_id"]=="d3"

    with ev.open(encoding="utf-8-sig",newline="") as f:
        events=list(csv.DictReader(f))
    assert {r["id"] for r in events if r["id"] in {"947992","1020511","1086452","1253935"}} == {"947992","1020511","1086452","1253935"}
    assert all(r["event_type"]=="resolution_candidate" for r in events if r["id"] in {"947992","1020511","1086452","1253935"})
    # Hiragana かかる is a real issuer resolution phrase; it must not be
    # downgraded to other_buyback_related_review.
    ry={r["id"]:r for r in events if r["id"] in {"ry1","ry2","ry3","ry4"}}
    assert ry["ry1"]["event_type"]=="resolution_candidate"
    assert ry["ry3"]["event_type"]=="resolution_candidate"
    assert ry["ry2"]["event_type"]=="monthly_status_candidate"
    assert ry["ry4"]["event_type"]=="monthly_status_candidate"
    assert [ry[x]["research_eligible_at_event"] for x in ["ry1","ry2","ry3","ry4"]]==["False","False","False","True"]
    assert ry["ry4"]["eligibility_trigger_disclosure_id"]=="ry4"
    assert ry["ry4"]["eligibility_start_timestamp"]=="2025-05-30 13:00:00"
    kd={r["id"]:r for r in events if r["id"] in {"k1","k2","k3","k4"}}
    assert kd["k1"]["event_type"]=="resolution_candidate"
    assert kd["k2"]["event_type"]=="tender_offer_result"
    assert kd["k3"]["event_type"]=="monthly_status_candidate"
    assert kd["k4"]["event_type"]=="monthly_status_candidate"
    assert [kd[x]["research_eligible_at_event"] for x in ["k1","k2","k3","k4"]]==["False","False","False","True"]
    assert kd["k4"]["eligibility_trigger_disclosure_id"]=="k4"
    assert kd["k4"]["eligibility_start_timestamp"]=="2026-07-06 15:30:00"
    a=[r for r in events if r["company_code"]=="11110"]
    assert [r["research_eligible_at_event"] for r in a]==["False","False","True"]
    a1=next(r for r in events if r["id"]=="a1")
    a0=next(r for r in events if r["id"]=="a0")
    assert a1["source_company_code"]=="11110" and a1["normalized_company_code"]=="1111"
    assert a1["market_data_code"]=="11110"
    assert a1["company_name_asof_timestamp"]=="2026-01-05 15:00:00"
    assert a1["availability_timestamp_source"]=="Yanoshin third-party TDnet index"
    assert a1["availability_timestamp_verification_status"]=="not_independently_verified_against_official_TDnet_history"
    assert a1["eligibility_scope"]=="issuer_level_title_activity_screen_not_program_linked"
    assert a0["source_company_code"]=="1111" and a0["normalized_company_code"]=="1111"
    assert a0["market_data_code"]=="11110"
    assert all(r["eligibility_start_timestamp"]=="" and r["eligibility_trigger_disclosure_id"]=="" for r in a[:2])
    assert any(r["id"]=="d3" for r in events)

    with mo.open(encoding="utf-8-sig",newline="") as f:
        months=list(csv.DictReader(f))
    jan=next(r for r in months if r["company_code"]=="11110" and r["snapshot_month"]=="2026-01")
    mar=next(r for r in months if r["company_code"]=="11110" and r["snapshot_month"]=="2026-03")
    assert jan["research_eligible_asof_month_end"]=="False" and jan["eligibility_start_timestamp"]==""
    assert jan["company_code"]=="11110" and jan["normalized_company_code"]=="1111"
    assert jan["market_data_code"]=="11110"
    assert jan["company_name"]=="A社"
    assert jan["availability_timestamp_source"]=="derived month-end from third-party index publication_datetime"
    assert jan["availability_timestamp_verification_status"]=="not_independently_verified_against_official_TDnet_history"
    assert mar["research_eligible_asof_month_end"]=="True" and mar["eligibility_start_timestamp"]=="2026-03-02 15:00:00"
    assert mar["company_name"]=="A新社"
    assert mar["company_name_asof_timestamp"]=="2026-03-02 15:00:00"
    assert mar["eligibility_scope"]=="issuer_level_title_activity_screen_not_program_linked"

print("PASS: sequential eligibility, no future backfill, hard cutoff, ToSTNeT route, as-of snapshots")
