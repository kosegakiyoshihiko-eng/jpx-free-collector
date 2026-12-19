#!/usr/bin/env python3
"""Parse EDINET type-5 CSV ZIPs while preserving all nine official columns and evidence.

Candidate matching is deliberately non-authoritative. It never assigns actual/limit/monthly
semantics without an approved taxonomy mapping and PDF validation.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,re,zipfile
from pathlib import Path

COLUMNS=["要素ID","項目名","コンテキストID","相対年度","連結・個別","期間・時点","ユニットID","単位","値"]
PATTERNS={
 "purchase_shares":r"取得株式数|買付株式数|取得した株式数|自己株式取得株数",
 "purchase_amount":r"取得価額|買付金額|取得金額|取得した株式の総額",
 "limit_shares":r"取得株式総数|取得し得る株式の総数|取得上限株数",
 "limit_amount":r"取得価額の総額|取得し得る株式の総額|取得上限金額",
 "period":r"取得期間|取得開始日|取得終了日",
 "cumulative":r"累計|累積",
}
def sha(b):return hashlib.sha256(b).hexdigest()
def classify_context(context,relative_year,consolidated,duration):
 s=" ".join([context or "",relative_year or "",consolidated or "",duration or ""])
 if "CurrentMonth" in s or "当月" in s:return "current_month_candidate"
 if "CurrentYear" in s or "当期" in s:return "current_year_candidate"
 if "Prior" in s or "前期" in s:return "prior_period_candidate"
 return "context_unresolved"
def parse_csv_bytes(data,doc_id,member):
 # EDINET guide: UTF-16LE TSV, nine columns. utf-16 handles LE BOM if present.
 text=data.decode("utf-16")
 lines=text.splitlines()
 if not lines: return []
 header=None
 for i,line in enumerate(lines[:20]):
  row=next(csv.reader([line],delimiter="\t"))
  if all(c in row for c in COLUMNS):header=i;break
 if header is None:raise ValueError("Official nine-column EDINET CSV header not found: "+member)
 out=[]
 for rn,line in enumerate(lines[header+1:],header+2):
  if not line.strip():continue
  vals=next(csv.reader([line],delimiter="\t"))
  if len(vals)<9: vals += [""]*(9-len(vals))
  if len(vals)>9: raise ValueError(f"Unexpected {len(vals)} columns at {member}:{rn}; preserve raw file and review")
  row=dict(zip(COLUMNS,vals))
  name=row["項目名"];candidates=[k for k,p in PATTERNS.items() if re.search(p,name)]
  out.append({"doc_id":doc_id,"member":member,"member_sha256":sha(data),"row_number":rn,
   **row,"candidate_fields":";".join(candidates),
   "context_class":classify_context(row["コンテキストID"],row["相対年度"],row["連結・個別"],row["期間・時点"]),
   "semantic_status":"candidate_only" if candidates else "unclassified",
   "source_type":"EDINET_type5_csv"})
 return out
def parse_zip(path):
 out=[]
 with zipfile.ZipFile(path) as z:
  bad=z.testzip()
  if bad:raise ValueError("Corrupt ZIP member: "+bad)
  for name in z.namelist():
   if name.lower().endswith(".csv"):
    out.extend(parse_csv_bytes(z.read(name),path.stem.replace("_csv",""),name))
 return out
def main():
 p=argparse.ArgumentParser();p.add_argument("zip",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 rows=parse_zip(a.zip);a.out.parent.mkdir(parents=True,exist_ok=True)
 with a.out.open("w",encoding="utf-8-sig",newline="") as f:
  if rows:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print(json.dumps({"facts":len(rows),"candidate_facts":sum(bool(x["candidate_fields"]) for x in rows),"output":str(a.out)},ensure_ascii=False))
if __name__=="__main__":main()
