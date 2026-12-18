import json, pathlib, urllib.parse, urllib.request, time
BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
OUT=pathlib.Path("buyback_probe"); OUT.mkdir(exist_ok=True)
tests=[]
for day in ["20220401","20220428","20260130","20261218"]:
    for limit in [300,500,1000,1500]:
        url=f"{BASE}/{day}.json2?"+urllib.parse.urlencode({"limit":limit})
        req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
        try:
            with urllib.request.urlopen(req,timeout=40) as r: data=json.loads(r.read().decode())
            items=data.get("items",[])
            hits=[]
            for item in items:
                x=item.get("Tdnet",item)
                title=str(x.get("title",""))
                if any(k in title for k in ["自己株式","自社株","自己株式の取得"]):
                    hits.append({"id":x.get("id"),"date":x.get("pubdate"),"code":x.get("company_code"),"company":x.get("company_name"),"title":title,"document_url":x.get("document_url")})
            tests.append({"date":day,"requested_limit":limit,"returned":len(items),"total_count":data.get("total_count"),"buyback_hits":len(hits),"sample":hits[:3],"status":"PASS"})
        except Exception as e:
            tests.append({"date":day,"requested_limit":limit,"status":"FAIL","error":str(e)[:300]})
        time.sleep(1.5)
result={"provider":"Yanoshin unofficial TDnet WEB-API","tests":tests,
"decision_rule":"A higher requested limit is accepted only if returned count exceeds 300 and increases monotonically on saturated days. If capped at 300, do not claim complete daily data."}
(OUT/"yanoshin_limit_probe.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
