import csv, datetime as dt, json, pathlib, time, urllib.parse, urllib.request, hashlib, sys

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
START=dt.date(2022,4,1)
END=dt.date.today()
LIMIT=5000
OUT=pathlib.Path("buyback_data"); OUT.mkdir(exist_ok=True)
rows=[]; daily=[]; errors=[]

def fetch_day(day):
    url=f"{BASE}/{day:%Y%m%d}.json?"+urllib.parse.urlencode({"limit":str(LIMIT)})
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        payload=json.loads(r.read().decode("utf-8"))
    items=payload.get("items",[])
    if not isinstance(items,list):
        raise RuntimeError("items is not a list")
    seen=set(); dayrows=[]
    for wrapper in items:
        item=wrapper.get("Tdnet",wrapper)
        docid=str(item.get("id",""))
        if not docid:
            raise RuntimeError("missing disclosure id")
        if docid in seen:
            raise RuntimeError(f"duplicate id within {day}: {docid}")
        seen.add(docid)
        pub=str(item.get("pubdate") or item.get("date") or "")
        code=str(item.get("company_code") or item.get("code") or "")
        company=str(item.get("company_name") or item.get("company") or "")
        title=str(item.get("title") or "")
        url_doc=str(item.get("document_url") or item.get("url") or "")
        dayrows.append({"id":docid,"publication_datetime":pub,"company_code":code,"company_name":company,"title":title,"document_url":url_doc})
    return dayrows, {"date":day.isoformat(),"requested_limit":LIMIT,"returned":len(items),"total_count":payload.get("total_count"),"unique_ids":len(seen),"saturated":len(items)>=LIMIT}

day=START
while day<=END:
    try:
        got,meta=fetch_day(day)
        rows.extend(got); daily.append(meta)
        if meta["saturated"]:
            errors.append({"date":day.isoformat(),"error":"daily result reached 5000 cap; day may be incomplete"})
    except Exception as e:
        errors.append({"date":day.isoformat(),"error":str(e)[:500]})
    time.sleep(1.05)
    day+=dt.timedelta(days=1)

# Deduplicate across days by stable disclosure ID; preserve conflict diagnostics.
by_id={}
conflicts=[]
for r in rows:
    old=by_id.get(r["id"])
    if old and old!=r: conflicts.append({"id":r["id"],"first":old,"later":r})
    else: by_id[r["id"]]=r
allrows=sorted(by_id.values(),key=lambda x:(x["publication_datetime"],x["id"]))
buyback_keywords=["自己株式の取得","自己株式取得","自社株買い","自己株式立会外買付","ToSTNeT-3","自己株式の公開買付け","自己株式の取得状況"]
# Broad candidate set; not all candidates are buybacks (e.g. disposal/compensation); retain type=needs_document_review.
candidates=[r for r in allrows if any(k in r["title"] for k in buyback_keywords)]
for name,data in [("tdnet_all_disclosures.csv",allrows),("tdnet_buyback_candidates.csv",candidates)]:
    with (OUT/name).open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=["id","publication_datetime","company_code","company_name","title","document_url"])
        w.writeheader(); w.writerows(data)
manifest={"provider":"Yanoshin third-party TDnet index; verify every record against original TDnet PDF",
 "start":START.isoformat(),"end":END.isoformat(),"daily_limit":LIMIT,"days_queried":len(daily),
 "daily_records":sum(x["returned"] for x in daily),"unique_disclosure_ids":len(allrows),
 "candidate_rows":len(candidates),"saturated_days":sum(x["saturated"] for x in daily),
 "error_days":len(errors),"conflicting_duplicate_ids":len(conflicts),
 "limitations":["Third-party index, not JPX official API.","A date returning exactly 5000 records is marked potentially incomplete.","No guarantee of archive completeness or commercial reuse rights.","Title filter is broad and requires PDF review; it includes disposals/compensation/ToSTNeT announcements."],
 "errors":errors[:200],"conflicts":conflicts[:50]}
(OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
(OUT/"daily_audit.json").write_text(json.dumps(daily,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(manifest,ensure_ascii=False,indent=2))
if errors or manifest["saturated_days"]:
    sys.exit(2)
