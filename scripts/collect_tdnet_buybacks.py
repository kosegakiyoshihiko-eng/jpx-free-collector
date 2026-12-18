import csv, datetime as dt, json, pathlib, time, urllib.parse, urllib.request, hashlib, sys, os

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
START=dt.date.fromisoformat(os.getenv("START_DATE","2022-04-01"))
END=dt.date.fromisoformat(os.getenv("END_DATE","2022-06-30"))
LIMIT=int(os.getenv("DAILY_LIMIT","5000"))
DELAY=float(os.getenv("REQUEST_DELAY_SECONDS","1.05"))
OUT=pathlib.Path("buyback_data"); OUT.mkdir(exist_ok=True)

BUYBACK_KEYWORDS=[
 "自己株式の取得","自己株式取得","自社株買い","自己株式立会外買付",
 "ToSTNeT-3","ToSTNeT－3","自己株式の公開買付け","自己株式の取得状況"
]

def fetch_day(day):
    url=f"{BASE}/{day:%Y%m%d}.json?"+urllib.parse.urlencode({"limit":str(LIMIT)})
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        payload=json.loads(r.read().decode("utf-8"))
    items=payload.get("items",[])
    if not isinstance(items,list):
        raise RuntimeError("API schema error: items is not a list")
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
          "total_count":payload.get("total_count"),"unique_ids":len(seen),
          "saturated":len(items)>=LIMIT}
    return dayrows,meta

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
            time.sleep(DELAY)
        day+=dt.timedelta(days=1)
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
      "start":start.isoformat(),"end":end.isoformat(),"daily_limit":LIMIT,
      "weekdays_queried":len(daily),"daily_records":sum(x["returned"] for x in daily),
      "unique_disclosure_ids":len(allrows),"candidate_rows":len(candidates),
      "saturated_days":sum(x["saturated"] for x in daily),"error_days":len(errors),
      "conflicting_duplicate_ids":len(conflicts),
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
      for p in sorted(OUT.glob("*.csv"))
    },ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k not in ("daily_audit","errors","conflicts")},ensure_ascii=False,indent=2))
    if errors or manifest["saturated_days"]:
        raise SystemExit(2)
    return manifest

if __name__=="__main__":
    collect(START,END)
