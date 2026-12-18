import json, pathlib, urllib.parse, urllib.request, time

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
OUT=pathlib.Path("buyback_probe"); OUT.mkdir(exist_ok=True)

def query(day, limit):
    url=f"{BASE}/{day}.json?"+urllib.parse.urlencode({"limit":str(limit)})
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=45) as r:
        data=json.loads(r.read().decode("utf-8"))
    items=data.get("items",[])
    rows=[]
    for x in items:
        td=x.get("Tdnet",x)
        rows.append({"id":str(td.get("id","")),"date":td.get("pubdate"),"code":str(td.get("company_code","")),
                     "company":td.get("company_name"),"title":td.get("title"),"document_url":td.get("document_url")})
    ids=[x["id"] for x in rows if x["id"]]
    return {"date":day,"requested_limit":limit,"returned":len(rows),"total_count":data.get("total_count"),
            "unique_ids":len(set(ids)),"duplicate_ids":len(ids)-len(set(ids)),"items":rows}

days=["20220428","20260130","20261218"]
limits=[1500,2000,3000,5000]
results=[]
for day in days:
    previous=None
    for limit in limits:
        try:
            r=query(day,limit)
            count=r["returned"]
            r["saturated"]=(count>=limit)
            r["increase_from_previous"]=None if previous is None else count-previous
            results.append(r)
            previous=count
            time.sleep(2)
            if count<limit:
                break
        except Exception as e:
            results.append({"date":day,"requested_limit":limit,"error":str(e)[:500]})
            break

summary={"provider":"Yanoshin unofficial TDnet WEB-API",
 "decision":"For each sampled date, increase limit until returned < requested_limit. A date remains incomplete if response equals requested limit at maximum tested limit.",
 "tests":[{k:v for k,v in r.items() if k!="items"} for r in results],
 "raw_results":results,
 "limitations":["Third-party API; completeness and reuse rights not guaranteed.","Daily count below requested limit is a practical completeness indicator, not proof against provider-side truncation.","Verify each PDF against issuer/official TDnet source."]}
(OUT/"yanoshin_high_limit_stress.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary["tests"],ensure_ascii=False,indent=2))
