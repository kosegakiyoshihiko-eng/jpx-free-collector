import csv, importlib.util, tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location("issuer_map","scripts/build_buyback_issuer_mapping_candidates.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
with tempfile.TemporaryDirectory() as td:
 root=Path(td); inp=root/"events.csv"
 rows=[
  {"disclosure_id":"1","publication_datetime":"2026-01-01 15:00:00","company_code":"137A0","company_name":"Ｇ－サンプル","event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定","document_url":"u1"},
  {"disclosure_id":"2","publication_datetime":"2026-02-01 15:00:00","company_code":"137A0","company_name":"サンプル","event_type":"monthly_status_candidate","title":"自己株式の取得状況","document_url":"u2"},
  {"disclosure_id":"3","publication_datetime":"2026-01-02 15:00:00","company_code":"72030","company_name":"トヨタ","event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定","document_url":"u3"},
  {"disclosure_id":"4","publication_datetime":"2026-01-03 15:00:00","company_code":"72031","company_name":"トヨタ優先株","event_type":"resolution_candidate","title":"自己株式取得に係る事項の決定","document_url":"u4"},
 ]
 with inp.open("w",encoding="utf-8-sig",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 res=mod.build(inp,root/"master.csv",root/"alias.csv",root/"dups.csv")
 with (root/"master.csv").open(encoding="utf-8-sig",newline="") as f: m=list(csv.DictReader(f))
 by={r["source_code_5"]:r for r in m}
 assert by["137A0"]["display_code_candidate_4"]=="137A"
 assert by["72030"]["display_code_candidate_4"]=="7203"
 assert by["72031"]["display_code_candidate_4"]==""
 assert by["72031"]["mapping_status"]=="manual_review_required"
 with (root/"alias.csv").open(encoding="utf-8-sig",newline="") as f: a=list(csv.DictReader(f))
 assert len(a)==4
 assert sum(x["name_pattern"]=="market_segment_prefix_candidate" for x in a)==1
 assert all(x["legal_name_change_confirmed"]=="False" for x in a)
 assert res["issuer_codes"]==3 and res["display_code_candidates"]==2
print("PASS: preserves source code, maps reserve-0 only, flags nonzero reserve code, does not equate observed aliases to legal name changes")
