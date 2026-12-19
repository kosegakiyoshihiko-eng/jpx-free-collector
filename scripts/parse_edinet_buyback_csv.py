#!/usr/bin/env python3
"""Auditable EDINET type-5 CSV fact extractor. Candidate labels are not confirmed facts."""
import argparse,csv,hashlib,json,zipfile
from pathlib import Path
ALIASES={"element_id":["要素ID","Element ID"],"element_name":["項目名","Element Name"],"context_id":["コンテキストID","Context ID"],"unit_id":["ユニットID","Unit ID"],"unit_name":["単位","Unit"],"decimals":["小数点以下桁数","Decimals"],"value":["値","Value"]}
PATTERNS={"purchase_shares":r"取得株式数|買付株式数|取得した株式数","purchase_amount":r"取得価額|買付金額|取得金額","limit_shares":r"取得株式総数|取得し得る株式の総数|取得上限株数","limit_amount":r"取得価額の総額|取得上限金額","period":r"取得期間|取得開始日|取得終了日","cumulative":r"累計|累積"}
import re
def sha(b): return hashlib.sha256(b).hexdigest()
def parse_bytes(data,doc_id,member):
 text=data.decode("utf-16")
 lines=text.splitlines()
 header=None; ix={}
 for n,line in enumerate(lines[:20]):
  row=next(csv.reader([line],delimiter="\t"))
  found={k:next((i for i,v in enumerate(row) if v.strip() in a),None) for k,a in ALIASES.items()}
  if found["element_id"] is not None and found["value"] is not None: header=n;ix=found;break
 if header is None: raise ValueError("Recognized EDINET CSV header not found: "+member)
 out=[]
 for rn,line in enumerate(lines[header+1:],header+2):
  if not line.strip(): continue
  vals=next(csv.reader([line],delimiter="\t"))
  def get(k):
   i=ix.get(k);return vals[i].strip() if i is not None and i<len(vals) else ""
  name=get("element_name")
  candidates=[k for k,p in PATTERNS.items() if re.search(p,name)]
  out.append({"doc_id":doc_id,"member":member,"member_sha256":sha(data),"row_number":rn,"element_id":get("element_id"),"element_name":name,"context_id":get("context_id"),"unit_id":get("unit_id"),"unit_name":get("unit_name"),"decimals":get("decimals"),"value_raw":get("value"),"candidate_fields":";".join(candidates),"semantic_status":"candidate_only" if candidates else "unclassified","source_type":"EDINET_type5_csv"})
 return out
def parse_zip(path):
 rows=[]
 with zipfile.ZipFile(path) as z:
  bad=z.testzip()
  if bad: raise ValueError("Corrupt ZIP member: "+bad)
  for name in z.namelist():
   if name.lower().endswith(".csv"): rows.extend(parse_bytes(z.read(name),path.stem.replace("_csv",""),name))
 return rows
def main():
 p=argparse.ArgumentParser();p.add_argument("zip",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 rows=parse_zip(a.zip);a.out.parent.mkdir(parents=True,exist_ok=True)
 with a.out.open("w",encoding="utf-8-sig",newline="") as f:
  if rows:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print(json.dumps({"facts":len(rows),"candidate_facts":sum(bool(x["candidate_fields"]) for x in rows),"output":str(a.out)},ensure_ascii=False))
if __name__=="__main__":main()
