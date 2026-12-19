import csv, datetime as dt, json, pathlib, time, urllib.parse, urllib.request, urllib.error, hashlib, sys, os

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
START=dt.date.fromisoformat(os.getenv("START_DATE","2022-04-01"))
END=dt.date.fromisoformat(os.getenv("END_DATE","2026-12-18"))
LIMIT=int(os.getenv("DAILY_LIMIT","5000"))
DELAY=float(os.getenv("REQUEST_DELAY_SECONDS","1.05"))
MAX_RETRIES=int(os.getenv("MAX_RETRIES","4"))
OUT=pathlib.Path("buyback_data"); OUT.mkdir(exist_ok=True)

BUYBACK_KEYWORDS=[
 "自己株式の取得","自己株式取得","自社株買い","自己株式立会外買付",
 "ToSTNeT-3","ToSTNeT－3","自己株式の公開買付け","自己株式の取得状況",
 "自己株式の市場買付","立会市場における取引による自己株式の買付け",
 "自己株式の買付状況","自己株式の買付けに関する",
 "自己株式（普通株式）の取得状況","自己株式（普通株式）取得",
 "自己株式の市場買い付け","自己株式に取得状況","自己株式 の取得状況",
 "自己株式の立会外買付取引","自己株取得に係る事項",
 "自己株式の消却および取得枠設定","自己株式に係る取得"
]

def request_json(day):
    url=f"{BASE}/{day:%Y%m%d}.json?"+urllib.parse.urlencode({"limit":str(LIMIT)})
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    last_error=None
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(req,timeout=45) as r:
                raw=r.read()
            payload=json.loads(raw.decode("utf-8"))
            if not isinstance(payload,dict) or not isinstance(payload.get("items"),list):
                raise RuntimeError("API schema error: payload.items must be a list")
            return payload
        except (urllib.error.URLError,urllib.error.HTTPError,TimeoutError,ConnectionError,json.JSONDecodeError,UnicodeDecodeError,RuntimeError) as e:
            last_error=e
            if attempt+1<MAX_RETRIES:
                time.sleep(min(2**attempt,16))
    raise RuntimeError(f"request failed after {MAX_RETRIES} attempts: {last_error}")

def fetch_day(day):
    payload=request_json(day)
    items=payload["items"]
    total=payload.get("total_count")
    if total is not None and int(total)!=len(items):
        raise RuntimeError(f"API count mismatch on {day}: total_count={total}, items={len(items)}")
    dayrows=[]; seen=set()
    for wrapper in items:
        if not isinstance(wrapper,dict):
            raise RuntimeError("API schema error: item is not an object")
        item=wrapper.get("Tdnet",wrapper)
        if not isinstance(item,dict):
            raise RuntimeError("API schema error: Tdnet record is not an object")
        docid=str(item.get("id") or "")
        if not docid:
            raise RuntimeError("API schema error: missing disclosure id")
        if docid in seen:
            raise RuntimeError(f"duplicate disclosure id within {day}: {docid}")
        seen.add(docid)
        dayrows.append({
          "id":docid,
          "publication_datetime":str(item.get("pubdate") or item.get("date") or ""),
          "company_code":str(item.get("company_code") or item.get("code") or ""),
          "company_name":str(item.get("company_name") or item.get("company") or ""),
          "title":str(item.get("title") or ""),
          "document_url":str(item.get("document_url") or item.get("url") or "")
        })
    meta={"date":day.isoformat(),"requested_limit":LIMIT,"returned":len(items),
          "total_count":int(total) if total is not None else None,"unique_ids":len(seen),
          "saturated":len(items)>=LIMIT}
    return dayrows,meta

def write_checkpoint(rows,daily,errors):
    (OUT/"daily_audit.json").write_text(json.dumps(daily,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"collection_progress.json").write_text(json.dumps({
      "completed_weekdays":len(daily),"records_seen":sum(x["returned"] for x in daily),
      "error_days":len(errors),"last_completed_date":daily[-1]["date"] if daily else None,
      "errors":errors
    },ensure_ascii=False,indent=2),encoding="utf-8")
    with (OUT/"raw_daily_records.jsonl").open("w",encoding="utf-8") as f:
        for row in rows: f.write(json.dumps(row,ensure_ascii=False)+"\n")

def collect(start,end):
    if end<start: raise ValueError("END_DATE must be on or after START_DATE")
    rows=[];daily=[];errors=[]
    day=start
    while day<=end:
        if day.weekday()<5:
            try:
                got,meta=fetch_day(day)
                rows.extend(got);daily.append(meta)
                if meta["saturated"]:
                    errors.append({"date":day.isoformat(),"error":f"daily response reached cap {LIMIT}; date may be incomplete"})
            except Exception as e:
                errors.append({"date":day.isoformat(),"error":str(e)[:500]})
                daily.append({"date":day.isoformat(),"requested_limit":LIMIT,"returned":None,"total_count":None,"unique_ids":0,"saturated":False,"error":str(e)[:500]})
            if len(daily)%10==0: write_checkpoint(rows,daily,errors)
            time.sleep(DELAY)
        day+=dt.timedelta(days=1)
    # Flush the final partial batch so daily_audit/progress cover the requested end date.
    write_checkpoint(rows,daily,errors)
    by_id={};conflicts=[]
    for row in rows:
        old=by_id.get(row["id"])
        if old is not None and old!=row:
            conflicts.append({"id":row["id"],"first":old,"later":row})
        elif old is None:
            by_id[row["id"]]=row
    allrows=sorted(by_id.values(),key=lambda x:(x["publication_datetime"],x["id"]))
    candidates=[r for r in allrows if any(k.lower() in r["title"].lower() for k in BUYBACK_KEYWORDS)]
    for name,data in [("tdnet_all_disclosures.csv",allrows),("tdnet_buyback_candidates.csv",candidates)]:
        with (OUT/name).open("w",newline="",encoding="utf-8-sig") as f:
            fields=["id","publication_datetime","company_code","company_name","title","document_url"]
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(data)
    manifest={
      "provider":"Yanoshin third-party TDnet index; every candidate must be checked against original issuer/TDnet PDF",
      "start":start.isoformat(),"end":end.isoformat(),"daily_limit":LIMIT,"max_retries":MAX_RETRIES,
      "weekdays_queried":len(daily),"daily_records":sum(x["returned"] or 0 for x in daily),
      "unique_disclosure_ids":len(allrows),"candidate_rows":len(candidates),
      "zero_record_days":sum(1 for x in daily if x["returned"]==0),
      "saturated_days":sum(1 for x in daily if x["saturated"]),
      "error_days":len(errors),"conflicting_duplicate_ids":len(conflicts),
      "daily_audit":daily,"errors":errors,"conflicts":conflicts,
      "limitations":[
        "Third-party index; not an official JPX API.",
        "A date reaching the requested cap may be incomplete.",
        "Title-based candidates include false positives and require PDF review.",
        "Archive completeness, historical coverage and reuse rights are not guaranteed.",
        "This stage collects disclosure metadata only; it does not claim parsed buyback financial data."
      ]
    }
    (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"sha256.json").write_text(json.dumps({
      p.name:hashlib.sha256(p.read_bytes()).hexdigest()
      for p in sorted(OUT.glob("*.csv"))+sorted(OUT.glob("*.jsonl"))
    },ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k not in ("daily_audit","errors","conflicts")},ensure_ascii=False,indent=2))
    if errors or manifest["saturated_days"]:
        raise SystemExit(2)
    return manifest

if __name__=="__main__":
    collect(START,END)
