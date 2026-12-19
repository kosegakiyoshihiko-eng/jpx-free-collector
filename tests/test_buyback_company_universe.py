import csv
import importlib.util
import pathlib
import tempfile

spec=importlib.util.spec_from_file_location("universe","scripts/build_buyback_program_candidate_universe.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
assert mod.classify("自己株式の取得及び自己株式の公開買付けに関するお知らせ")=="resolution_candidate"
assert mod.classify("自己株式の公開買付けの結果に関するお知らせ")=="tender_offer_result"

with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td)
    inp=root/"all.csv"; out=root/"out.csv"
    fields=["id","publication_datetime","company_code","company_name","title"]
    rows=[
      ["1","2022-01-01 10:00","12340","A","自己株式取得に係る事項の決定に関するお知らせ"],
      ["2","2022-02-01 10:00","12340","A","自己株式の市場買付けに関するお知らせ"],
      ["3","2022-03-01 10:00","12340","A","自己株式の市場買付けに関するお知らせ"],
      ["4","2022-04-01 10:00","12340","A","ToSTNeT-3による自己株式の買付けに関するお知らせ"],
      ["5","2022-04-02 10:00","12340","A","ToSTNeT-3による自己株式の取得結果に関するお知らせ"],
      ["6","2022-01-01 10:00","56780","B","自己株式取得に係る事項の決定に関するお知らせ"],
      ["7","2022-02-01 10:00","56780","B","自己株式の市場買付けに関するお知らせ"],
      ["8","2022-01-01 10:00","90120","C","Ｅ種優先株式（自己株式）に係る金銭対価の取得条項の行使による取得完了"],
      ["9","2022-01-01 10:00","34560","D","決算短信"],
      ["947992","2023-08-04 14:30","90720","ニッコンＨＤ","自己株取得に係る事項の決定に関するお知らせ"],
      ["1020511","2024-06-27 15:40","93630","大運","自己株取得に係る事項の決定に関するお知らせ"],
      ["1086452","2025-04-23 15:30","37600","ケイブ","自己株取得に係る事項の決定に関するお知らせ"],
      ["1253935","2026-05-19 15:30","72130","レシップＨＤ","自己株取得に係る事項の決定に関するお知らせ"],
      ["14","2022-05-01 10:00","1234","A新","自己株式の消却に関するお知らせ"],
    ]
    with inp.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)
    summary=mod.build(inp,out,min_status=2)
    with out.open(encoding="utf-8-sig",newline="") as f: got=list(csv.DictReader(f))
    a=next(x for x in got if x["company_code"]=="12340")
    b=next(x for x in got if x["company_code"]=="56780")
    c=next(x for x in got if x["company_code"]=="90120")
    assert a["program_research_candidate"]=="True"
    assert a["monthly_status_candidates"]=="2" and a["tostnet_disclosures"]=="2"
    assert a["company_code"]=="12340"
    assert a["company_name"]=="A"
    assert a["company_name_variants"]=="A;A新"
    assert a["source_company_codes"]=="1234;12340"
    assert b["program_research_candidate"]=="False"
    assert c["resolution_candidates"]=="0"
    assert summary["program_research_candidates"]==1
    assert len([x for x in got if x["company_code"]=="12340"])==1
    assert {x["company_code"] for x in got} >= {"90720","93630","37600","72130"}
    assert all(x["resolution_candidates"]=="1" for x in got if x["company_code"] in {"90720","93630","37600","72130"})
print("PASS: company grouping, candidate threshold, ToSTNeT count, excluded preferred-share event")
