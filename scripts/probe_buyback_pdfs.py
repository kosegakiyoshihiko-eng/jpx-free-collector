import json, pathlib, urllib.request, urllib.parse, hashlib, time, re
import pymupdf

OUT=pathlib.Path("buyback_pdf_probe"); OUT.mkdir(exist_ok=True)
BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
CASES=[
 {"label":"2026-12-18","path":"20261218.json","keywords":["自己株式の取得状況","自己株式立会外買付取引","自己株式の取得結果"]},
 {"label":"2026-12-03","path":"20261203.json","keywords":["自己株式の取得状況","自己株式の取得結果"]},
 {"label":"2026-11-05","path":"20261105.json","keywords":["自己株式の取得","自己株式の公開買付け"]},
]
def get_json(url):
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=45) as r: return json.loads(r.read().decode("utf-8"))
def download_pdf(url,dest):
    candidates=[url]
    if "rd.php?" in url:
        candidates.append(url.split("rd.php?",1)[1])
    errors=[]
    for candidate in dict.fromkeys(candidates):
        try:
            req=urllib.request.Request(candidate,headers={"User-Agent":"Mozilla/5.0","Accept":"application/pdf,*/*"})
            with urllib.request.urlopen(req,timeout=45) as r:
                data=r.read()
                final_url=r.geturl()
            if not data.startswith(b"%PDF"):
                raise RuntimeError(f"response is not PDF: {data[:80]!r}")
            dest.write_bytes(data)
            return data,candidate,final_url
        except Exception as e:
            errors.append(f"{candidate}: {type(e).__name__}: {e}")
    raise RuntimeError("all URL variants failed: "+" || ".join(errors))

results=[]
for case in CASES:
    url=f"{BASE}/{case['path']}?"+urllib.parse.urlencode({"limit":"1500"})
    try:
        payload=get_json(url)
    except Exception as e:
        results.append({"sample_date":case["label"],"status":"API_FAIL","error":str(e)})
        continue
    items=payload.get("items",[])
    selected=[]
    for wrapper in items:
        x=wrapper.get("Tdnet",wrapper)
        title=str(x.get("title") or "")
        if any(k in title for k in case["keywords"]):
            selected.append(x)
    if not selected:
        results.append({"sample_date":case["label"],"status":"NO_CANDIDATE","returned":len(items)})
        continue
    # Try candidates in order until one actual PDF downloads; preserve failed URLs as evidence.
    successes=[]
    failures=[]
    for i,x in enumerate(selected[:12]):
        docurl=str(x.get("document_url") or x.get("url") or "")
        if not docurl:
            failures.append({"id":x.get("id"),"title":x.get("title"),"error":"missing document URL"})
            continue
        safeid=re.sub(r"[^A-Za-z0-9_-]","_",str(x.get("id") or f"{case['label']}_{i}"))
        dest=OUT/(safeid+".pdf")
        try:
            data,used,final=download_pdf(docurl,dest)
            doc=pymupdf.open(dest)
            text="\n".join(p.get_text("text") for p in doc)
            (OUT/(safeid+".txt")).write_text(text,encoding="utf-8")
            snippets=[]
            lines=text.splitlines()
            for n,line in enumerate(lines):
                if any(k in line for k in ["取得","買付","取得株式","取得株数","取得価額","取得金額","上限","累計","当月","消却","公開買付"]):
                    snippets.append(" | ".join(z.strip() for z in lines[max(0,n-1):min(len(lines),n+3)] if z.strip()))
            successes.append({"id":str(x.get("id")),"company_code":x.get("company_code"),"company_name":x.get("company_name"),
              "title":x.get("title"),"api_document_url":docurl,"downloaded_url":used,"final_url":final,
              "bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"pages":len(doc),
              "text_chars":len(text),"has_text":bool(text.strip()),"text_preview":text[:1200],"keyword_snippets":snippets[:25]})
            if len(successes)>=2: break
        except Exception as e:
            failures.append({"id":str(x.get("id")),"company_code":x.get("company_code"),"company_name":x.get("company_name"),
              "title":x.get("title"),"url":docurl,"error":str(e)[:500]})
        time.sleep(0.5)
    results.append({"sample_date":case["label"],"api_returned":len(items),"candidate_count":len(selected),
      "download_successes":successes,"download_failures":failures[:12],
      "status":"PASS" if successes else "PDF_DOWNLOAD_FAIL"})
    time.sleep(1.1)

summary={"provider":"Yanoshin TDnet index to original TDnet PDF","results":results,
 "note":"Recent representative samples are used to separate current PDF access from older archive availability. No amount parser is claimed yet."}
(OUT/"sample_pdf_extraction_report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
if not any(x.get("download_successes") for x in results):
    raise SystemExit(1)
