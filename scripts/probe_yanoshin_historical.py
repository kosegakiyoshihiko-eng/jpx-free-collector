import json, pathlib, urllib.parse, urllib.request, time

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
OUT=pathlib.Path("buyback_probe"); OUT.mkdir(exist_ok=True)

def fetch(path, params=None):
    url=f"{BASE}/{path}"
    if params: url += "?" + urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        body=r.read()
    return url,json.loads(body.decode("utf-8"))

def normalize(item):
    td=item.get("Tdnet",item.get("tdnet",item))
    return {
      "date":td.get("date") or td.get("pubdate") or td.get("disclosed_at"),
      "time":td.get("time"),
      "code":td.get("code") or td.get("company_code"),
      "company":td.get("company_name") or td.get("company"),
      "title":td.get("title") or td.get("disclosure_title"),
      "url":td.get("url") or td.get("pdf_url") or td.get("document_url"),
      "raw_keys":list(td.keys())
    }

tests=[]
for label,path,params in [
 ("toyota_company","7203.json",{"limit":"300"}),
 ("historical_month","20260101-20260131.json",{"limit":"300"}),
 ("historical_2022_month","20220401-20220430.json",{"limit":"300"})
]:
    try:
        url,data=fetch(path,params)
        items=data.get("items",[])
        norm=[normalize(x) for x in items]
        hits=[x for x in norm if x["title"] and any(k in x["title"] for k in ["自己株式","自社株","取得状況"])]
        tests.append({"test":label,"status":"PASS","url":url,"total_count":data.get("total_count"),"items":len(items),
          "buyback_hits":len(hits),"sample_buybacks":hits[:8],"sample_item_keys":list(items[0].keys()) if items else []})
        time.sleep(2)
    except Exception as e:
        tests.append({"test":label,"status":"FAIL","error":str(e)[:500]})
result={"provider":"Yanoshin TDnet Web API","tests":tests,
 "limitations":["Third-party index; verify each disclosure against original issuer/JPX PDF.","Historical coverage and pagination limits not established by these probes.","No SLA or commercial reuse permission established.","No scraping of JPX official TDnet viewer."]}
(OUT/"yanoshin_historical_probe.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if not any(x["status"]=="PASS" and x["items"]>0 for x in tests): raise SystemExit(1)
