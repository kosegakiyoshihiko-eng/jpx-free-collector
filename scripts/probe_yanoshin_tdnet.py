import json, pathlib, urllib.parse, urllib.request, time

BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
OUT=pathlib.Path("buyback_probe")
OUT.mkdir(exist_ok=True)

def get(path, params=None):
    url=f"{BASE}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"IRCS-JPX-Research/1.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        raw=r.read()
    return url,json.loads(raw.decode("utf-8"))

tests=[]
for label,path,params in [
    ("recent","recent.json",{"limit":"20"}),
    ("toyota","7203.json",{"limit":"100"}),
    ("buyback_recent","recent.json",{"limit":"300"}),
]:
    try:
        url,data=get(path,params)
        items=data.get("items",[])
        titles=[str(x.get("Tdnet",{}).get("title","")) for x in items]
        buybacks=[x for x in items if any(k in str(x.get("Tdnet",{}).get("title","")) for k in ["自己株式","自社株","自己株式の取得","取得状況"])]
        tests.append({"test":label,"status":"PASS","url":url,"total_count":data.get("total_count"),"items":len(items),"buyback_title_hits":len(buybacks),"sample_titles":titles[:10]})
        time.sleep(2)
    except Exception as e:
        tests.append({"test":label,"status":"FAIL","error":str(e)[:500]})

result={"provider":"Yanoshin TDnet WEB-API (unofficial third-party index)","tests":tests,
        "limitations":["Third-party service, not JPX official API.","Index metadata and document URLs only; verify source PDFs at issuer/JPX origin.","No documented SLA or rate limit found in inspected public API page.","Do not scrape JPX's official TDnet viewer; JPX explicitly asks users to refrain from automated scraping.","This probe does not establish historical completeness or reuse rights."]}
(OUT/"yanoshin_api_probe.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if not any(x["status"]=="PASS" for x in tests):
    raise SystemExit(1)
