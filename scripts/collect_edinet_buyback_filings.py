#!/usr/bin/env python3
"""Incremental EDINET collector for self-share purchase status reports (docType 220/230).

Preserves source ZIPs and metadata. It does not interpret financial facts; a
form-aware parser must be separately validated. API keys are read from env only.
"""
from __future__ import annotations
import argparse, hashlib, json, os, sqlite3, time, zipfile, io
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE="https://api.edinet-fsa.go.jp/api/v2"
DOC_TYPES={"220","230"}
SCHEMA="""CREATE TABLE IF NOT EXISTS filings(
doc_id TEXT PRIMARY KEY,file_date TEXT NOT NULL,submit_datetime TEXT,edinet_code TEXT,
sec_code TEXT,filer_name TEXT,doc_type_code TEXT,form_code TEXT,doc_description TEXT,
parent_doc_id TEXT,xbrl_flag INTEGER,csv_flag INTEGER,pdf_flag INTEGER,
download_status TEXT NOT NULL DEFAULT 'metadata_only',zip_path TEXT,zip_sha256 TEXT,
csv_download_status TEXT NOT NULL DEFAULT 'pending',csv_zip_path TEXT,csv_zip_sha256 TEXT,
downloaded_at_utc TEXT,http_status INTEGER,error TEXT,metadata_json TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_filings_date ON filings(file_date);
CREATE INDEX IF NOT EXISTS idx_filings_sec ON filings(sec_code);"""

def sha256(data): return hashlib.sha256(data).hexdigest()
def init_db(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path); c.executescript(SCHEMA)
    cols={r[1] for r in c.execute('PRAGMA table_info(filings)')}
    for name,decl in [('csv_download_status',\"TEXT NOT NULL DEFAULT 'pending'\"),('csv_zip_path','TEXT'),('csv_zip_sha256','TEXT')]:
        if name not in cols: c.execute(f'ALTER TABLE filings ADD COLUMN {name} {decl}')
    c.commit(); return c
def upsert(c,day,x):
    if not x.get("docID"): return
    v=(x["docID"],day,x.get("submitDateTime"),x.get("edinetCode"),x.get("secCode"),
       x.get("filerName"),x.get("docTypeCode"),x.get("formCode"),x.get("docDescription"),
       x.get("parentDocID"),int(str(x.get("xbrlFlag","0"))=="1"),
       int(str(x.get("csvFlag","0"))=="1"),int(str(x.get("pdfFlag","0"))=="1"),
       json.dumps(x,ensure_ascii=False,sort_keys=True))
    c.execute("""INSERT INTO filings(doc_id,file_date,submit_datetime,edinet_code,sec_code,
    filer_name,doc_type_code,form_code,doc_description,parent_doc_id,xbrl_flag,csv_flag,
    pdf_flag,metadata_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(doc_id) DO UPDATE SET file_date=excluded.file_date,
    submit_datetime=excluded.submit_datetime,edinet_code=excluded.edinet_code,
    sec_code=excluded.sec_code,filer_name=excluded.filer_name,doc_type_code=excluded.doc_type_code,
    form_code=excluded.form_code,doc_description=excluded.doc_description,
    parent_doc_id=excluded.parent_doc_id,xbrl_flag=excluded.xbrl_flag,
    csv_flag=excluded.csv_flag,pdf_flag=excluded.pdf_flag,metadata_json=excluded.metadata_json""",v)
def get_json(url,key):
    req=Request(url,headers={"Subscription-Key":key,"User-Agent":"IRCS-BUYBACK-DATA-PIPELINE-01/1.0"})
    with urlopen(req,timeout=60) as r: obj=json.loads(r.read().decode("utf-8-sig"))
    meta=obj.get("metadata",{})
    if str(meta.get("status","200"))!="200": raise RuntimeError(f"EDINET status {meta.get('status')}: {meta.get('message')}")
    return obj
def get_zip(doc_id,key):
    q=urlencode({"type":"1","Subscription-Key":key})
    req=Request(f"{BASE}/documents/{doc_id}?{q}",headers={"User-Agent":"IRCS-BUYBACK-DATA-PIPELINE-01/1.0"})
    with urlopen(req,timeout=120) as r: data=r.read(); status=r.status
    if status!=200 or not data.startswith(b"PK"): raise RuntimeError(f"Unexpected document response HTTP={status}")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        bad=z.testzip()
        if bad: raise RuntimeError(f"Corrupt ZIP member: {bad}")
    return data
def collect(start,end,key,out,list_wait=60,doc_wait=3,metadata_only=False,max_days=None):
    out.mkdir(parents=True,exist_ok=True); raw=out/"raw_zip"; raw.mkdir(exist_ok=True)
    c=init_db(out/"edinet_buyback.sqlite3")
    report={"start":str(start),"end":str(end),"listed_days":0,"target_filings":0,
            "downloaded":0,"cached":0,"csv_downloaded":0,"csv_cached":0,"no_xbrl":0,"no_csv":0,"errors":[]}
    day=start
    try:
      while day<=end and (max_days is None or report["listed_days"]<max_days):
        ds=day.isoformat(); q=urlencode({"date":ds,"type":"2","Subscription-Key":key})
        try:
          obj=get_json(f"{BASE}/documents.json?{q}",key); report["listed_days"]+=1
          for x in obj.get("results") or []:
            if str(x.get("docTypeCode","")) not in DOC_TYPES: continue
            report["target_filings"]+=1; upsert(c,ds,x); doc=x["docID"]
            if metadata_only: continue
            if str(x.get("xbrlFlag","0"))=="1":
              old=c.execute("SELECT download_status,zip_path FROM filings WHERE doc_id=?",(doc,)).fetchone()
              if old and old[0]=="downloaded" and old[1] and Path(old[1]).is_file():
                report["cached"]+=1
              else:
                try:
                  data=get_zip(doc,key,"1"); dest=raw/f"{doc}_xbrl.zip"; tmp=dest.with_suffix(".zip.tmp")
                  tmp.write_bytes(data); tmp.replace(dest)
                  c.execute("""UPDATE filings SET download_status='downloaded',zip_path=?,zip_sha256=?,downloaded_at_utc=?,http_status=200,error=NULL WHERE doc_id=?""",(str(dest),sha256(data),datetime.now(timezone.utc).isoformat(),doc))
                  report["downloaded"]+=1; c.commit(); time.sleep(doc_wait)
                except Exception as e:
                  c.execute("UPDATE filings SET download_status='error',error=? WHERE doc_id=?",(str(e),doc))
                  report["errors"].append({"doc_id":doc,"type":1,"error":str(e)}); c.commit()
            else:
              c.execute("UPDATE filings SET download_status='no_xbrl' WHERE doc_id=?",(doc,)); report["no_xbrl"]+=1
            if str(x.get("csvFlag","0"))=="1":
              oldcsv=c.execute("SELECT csv_download_status,csv_zip_path FROM filings WHERE doc_id=?",(doc,)).fetchone()
              if oldcsv and oldcsv[0]=="downloaded" and oldcsv[1] and Path(oldcsv[1]).is_file():
                report["csv_cached"]+=1
              else:
                try:
                  data=get_zip(doc,key,"5"); dest=raw/f"{doc}_csv.zip"; tmp=dest.with_suffix(".zip.tmp")
                  tmp.write_bytes(data); tmp.replace(dest)
                  c.execute("UPDATE filings SET csv_download_status='downloaded',csv_zip_path=?,csv_zip_sha256=? WHERE doc_id=?",(str(dest),sha256(data),doc))
                  report["csv_downloaded"]+=1; c.commit(); time.sleep(doc_wait)
                except Exception as e:
                  c.execute("UPDATE filings SET csv_download_status='error',error=? WHERE doc_id=?",(str(e),doc))
                  report["errors"].append({"doc_id":doc,"type":5,"error":str(e)}); c.commit()
            else:
              c.execute("UPDATE filings SET csv_download_status='no_csv' WHERE doc_id=?",(doc,)); report["no_csv"]+=1
        except Exception as e: report["errors"].append({"date":ds,"error":str(e)})
        c.commit(); day+=timedelta(days=1)
        if day<=end and (max_days is None or report["listed_days"]<max_days): time.sleep(list_wait)
    finally: c.close()
    (out/"collection_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",required=True); p.add_argument("--end",required=True)
    p.add_argument("--out",required=True); p.add_argument("--api-key-env",default="EDINET_API_KEY")
    p.add_argument("--list-wait",type=float,default=60); p.add_argument("--document-wait",type=float,default=3)
    p.add_argument("--metadata-only",action="store_true"); p.add_argument("--max-days",type=int)
    a=p.parse_args(); key=os.environ.get(a.api_key_env)
    if not key: raise SystemExit(f"Set {a.api_key_env}; API key is never accepted as a CLI argument.")
    print(json.dumps(collect(date.fromisoformat(a.start),date.fromisoformat(a.end),key,
      Path(a.out),a.list_wait,a.document_wait,a.metadata_only,a.max_days),ensure_ascii=False,indent=2))
if __name__=="__main__": main()
