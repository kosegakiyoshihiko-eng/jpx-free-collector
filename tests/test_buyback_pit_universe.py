import csv, importlib.util, tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location("pit","scripts/build_buyback_pit_universe.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
rows=[
 ["a1","2026-01-05 15:00:00","11110","A社","自己株式の取得に係る事項の決定に関するお知らせ","u1"],
 ["a2","2026-02-02 15:00:00","11110","A社","自己株式の取得状況に関するお知らせ","u2"],
 ["a3","2026-03-02 15:00:00","11110","A社","自己株式の取得状況に関するお知らせ","u3"],
 ["b1","2026-01-05 15:00:00","22220","B社","自己株式の取得に係る事項の決定に関するお知らせ","u4"],
 ["b2","2026-02-02 15:00:00","22220","B社","自己株式の取得状況に関するお知らせ","u5"],
 ["c1","2026-01-05 15:00:00","33330","C社","自己株式の取得に係る事項の決定に関するお知らせ","u6"],
 ["c2","2026-02-02 15:00:00","33330","C社","ToSTNeT-3による自己株式の買付けに関するお知らせ","u7"],
 ["c3","2026-02-03 15:00:00","33330","C社","ToSTNeT-3による自己株式の取得結果に関するお知らせ","u8"],
]
with tempfile.TemporaryDirectory() as td:
 td=Path(td); inp=td/"input.csv"; fields=["id","publication_datetime","company_code","company_name","title","document_url"]
 with inp.open("w",encoding="utf-8-sig",newline="") as f:
  w=csv.writer(f); w.writerow(fields); w.writerows(rows)
 ev=td/"events.csv"; elig=td/"elig.csv"; mon=td/"monthly.csv"
 r=mod.build(inp,ev,elig,mon,"2026-03")
 assert r["companies_with_self_share_titles"]==3 and r["eligible_companies_at_cutoff"]==2 and r["event_ids_unique"]
 with elig.open(encoding="utf-8-sig",newline="") as f: e=list(csv.DictReader(f))
 by={x["company_code"]:x for x in e}
 assert by["11110"]["eligibility_trigger_disclosure_id"]=="a3"
 assert by["33330"]["eligibility_trigger_disclosure_id"]=="c3"
 assert by["11110"]["monthly_status_count_at_eligibility"]=="2"
 assert "22220" not in by
 with ev.open(encoding="utf-8-sig",newline="") as f: es=list(csv.DictReader(f))
 a=[x for x in es if x["company_code"]=="11110"]
 assert [x["research_eligible_at_event"] for x in a]==["False","False","True"]
 with mon.open(encoding="utf-8-sig",newline="") as f: ms=list(csv.DictReader(f))
 jan=next(x for x in ms if x["company_code"]=="11110" and x["snapshot_month"]=="2026-01")
 mar=next(x for x in ms if x["company_code"]=="11110" and x["snapshot_month"]=="2026-03")
 assert jan["research_eligible_asof_month_end"]=="False" and mar["research_eligible_asof_month_end"]=="True"
print("PASS: sequential eligibility, no future backfill, ToSTNeT route, month-end as-of snapshots")
