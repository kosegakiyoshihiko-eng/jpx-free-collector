import json, pathlib, urllib.request, urllib.parse, datetime as dt, time

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
OUT=pathlib.Path("buyback_probe"); OUT.mkdir(exist_ok=True)

def fetch(path, limit=300):
    url=f"{BASE}/{path}?"+urllib.parse.urlencode({"limit":str(limit)})
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        payload=json.loads(r.read().decode("utf-8"))
    items=payload.get("items",[])
    # Actual schema wraps each record under Tdnet.
    normalized=[]
    for wrapper in items:
        x=wrapper.get("Tdnet",wrapper)
        normalized.append({
            "id":x.get("id"),
            "date":x.get("pubdate"),
            "code":x.get("company_code"),
            "company":x.get("company_name"),
            "title":x.get("title"),
            "document_url":x.get("document_url") or x.get("url")
        })
    return {"url":url,"total_count":payload.get("total_count"),"items":len(items),"records":normalized}

dates=["2022-04-01","2022-04-28","2026-01-30","2026-12-18"]
results=[]
for day in dates:
    key=dt.date.fromisoformat(day).strftime("%Y%m%d")
    try:
        r=fetch(key+".json")
        buybacks=[x for x in r["records"] if x["title"] and any(k in x["title"] for k in ["自己株式の取得","自社株買い","自己株式取得","自己株式の公開買付け"])]
        results.append({"date":day,"status":"PASS","total_count":r["total_count"],"items":r["items"],"buyback_hits":len(buybacks),"sample":buybacks[:5],"saturated":r["items"]>=300})
    except Exception as e:
        results.append({"date":day,"status":"FAIL","error":str(e)[:400]})
    time.sleep(1.2)
summary={
 "provider":"Yanoshin TDnet API, third-party index",
 "tests":results,
 "decision":"Use daily queries, not monthly queries, if daily results are below the 300-record cap. Any date returning 300 records is saturated and requires a smaller time window or alternate source.",
 "limitations":["Daily queries reduce but do not eliminate the 300-item cap.","The API is not an official JPX endpoint.","Every document must be verified against the original TDnet PDF.","Historical completeness and commercial reuse rights remain unverified."]
}
(OUT/"yanoshin_daily_slicing_probe.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
