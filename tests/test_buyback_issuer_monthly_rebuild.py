import importlib.util,tempfile
from pathlib import Path
import pandas as pd
s=importlib.util.spec_from_file_location("m","scripts/rebuild_buyback_issuer_monthly_panel.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
 p=Path(td);src=p/"e.csv";out=p/"o.csv";al=p/"a.csv"
 rows=[
 ["1","33230","Ｊ－レカム","2022-04-01 15:30:00","monthly_status_candidate"],
 ["2","33230","レカム","2022-04-04 15:00:00","correction"],
 ["3","33230","レカム","2022-05-02 15:00:00","monthly_status_candidate"],
 ["4","43880","Ｇ－エーアイ","2025-12-01 15:30:00","monthly_status_candidate"],
 ["5","43880","エーアイ","2025-12-09 15:30:00","monthly_status_candidate"],
 ["6","43880","エーアイ","2026-12-01 15:30:00","monthly_status_candidate"]]
 pd.DataFrame(rows,columns=["disclosure_id","company_code","company_name","publication_datetime","event_type"]).to_csv(src,index=False)
 r=m.rebuild(src,out,al);d=pd.read_csv(out,dtype=str).fillna("")
 assert r["events"]==5 and r["duplicate_keys"]==0
 a=d[(d.company_code=="33230")&(d.event_month=="2022-04")].iloc[0]
 assert int(a.monthly_status_candidate)==1 and int(a.correction)==1 and int(a.source_event_count)==2
 b=d[(d.company_code=="43880")&(d.event_month=="2025-12")].iloc[0]
 assert int(b.monthly_status_candidate)==2 and "Ｇ－エーアイ" in b.company_name_variants_in_month
 assert "2026-12" not in set(d.event_month)
 bad=p/"bad.csv";pd.concat([pd.read_csv(src),pd.read_csv(src).iloc[[0]]]).to_csv(bad,index=False)
 try:m.rebuild(bad,p/"badout.csv",p/"badalias.csv")
 except ValueError as e:assert "Duplicate disclosure IDs" in str(e)
 else:raise AssertionError("duplicate IDs must fail")
print("PASS: alias aggregation, event IDs, cumulative counts, cutoff, duplicate-ID rejection")
