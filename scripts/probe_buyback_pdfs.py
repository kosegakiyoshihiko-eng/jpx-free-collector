import json, pathlib, urllib.request, urllib.parse, hashlib, time, re
import pymupdf

OUT=pathlib.Path("buyback_pdf_probe"); OUT.mkdir(exist_ok=True)
BASE="https://webapi.yanoshin.jp/webapi/tdnet/list"
CASES=[
 {"label":"2022-04-01","path":"20220401.json","keywords":["自己株式の取得状況","自己株式取得に係る事項の決定"]},
 {"label":"2022-04-28","path":"20220428.json","keywords":["自己株式の取得状況及び取得終了","自己株式立会外買付取引"]},
 {"label":"2026-12-18","path":"20261218.json","keywords":["自己株式の取得状況","自己株式立会外買付取引"]},
]
def get_json(url):
    req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=45) as r: return json.loads(r.read().decode("utf-8"))
def download_pdf(url,dest):
    # Yanoshin document_url may be a redirect wrapper. Follow it and retry direct TDnet URL if needed.
    candidates=[url]
    if "rd.php?" in url:
        candidates.append(url.split("rd.php?",1)[1])
    errors=[]
    for candidate in candidates:
        for attempt in range(2):
            try:
                req=urllib.request.Request(candidate,headers={"User-Agent":"Mozilla/5.0","Accept":"application/pdf,*/*"})
                with urllib.request.urlopen(req,timeout=45) as r: data=r.read()
                if not data.startswith(b"%PDF"):
                    raise RuntimeError(f"response is not PDF: {data[:80]!r}")
                dest.write_bytes(data)
                return data,candidate
            except Exception as e:
                errors.append(f"{candidate}: {type(e).__name__}: {e}")
                time.sleep(1+attempt)
    raise RuntimeError("all document URL variants failed: "+" || ".join(errors))

results=[]
for case in CASES:
    url=f"{BASE}/{case['path']}?"+urllib.parse.urlencode({"limit":"1500"})
    payload=get_json(url)
    items=payload.get("items",[])
    selected=[]
    for wrapper in items:
        x=wrapper.get("Tdnet",wrapper)
        title=str(x.get("title") or "")
        if any(k in title for k in case["keywords"]):
            selected.append(x)
    if not selected:
        raise RuntimeError(f"No matching disclosure candidates for {case['label']}")
    # choose up to two distinct relevant disclosure types per sample date
    for i,x in enumerate(selected[:2]):
        docurl=str(x.get("document_url") or x.get("url") or "")
        if not docurl: raise RuntimeError(f"missing document URL: {x.get('id')}")
        safeid=re.sub(r"[^A-Za-z0-9_-]","_",str(x.get("id") or f"{case['label']}_{i}"))
        dest=OUT/(safeid+".pdf")
        data,used=download_pdf(docurl,dest)
        doc=pymupdf.open(dest)
        text="\n".join(p.get_text("text") for p in doc)
        (OUT/(safeid+".txt")).write_text(text,encoding="utf-8")
        keywords=["取得","買付","取得株式","取得株数","取得価額","取得金額","上限","累計","当月","消却","公開買付"]
        lines=text.splitlines(); snippets=[]
        for n,line in enumerate(lines):
            if any(k in line for k in keywords):
                snippets.append(" | ".join(z.strip() for z in lines[max(0,n-1):min(len(lines),n+3)] if z.strip()))
        results.append({"sample_date":case["label"],"id":str(x.get("id")),"company_code":x.get("company_code"),
          "company_name":x.get("company_name"),"title":x.get("title"),"api_document_url":docurl,
          "downloaded_url":used,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
          "pages":len(doc),"text_chars":len(text),"has_text":bool(text.strip()),
          "text_preview":text[:1200],"keyword_snippets":snippets[:25]})
        time.sleep(1.2)

summary={"status":"PASS","provider":"Yanoshin index to original TDnet PDF; sample only",
 "samples":results,"limitations":["Only selected examples are tested, not all 28,662 candidate PDFs.",
 "PDF extraction does not yet imply validated amount/share parsing.",
 "Every document remains subject to original disclosure review."]}
(OUT/"sample_pdf_extraction_report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":summary["status"],"samples":[{"date":x["sample_date"],"id":x["id"],"company":x["company_name"],"title":x["title"],"bytes":x["bytes"],"pages":x["pages"],"text_chars":x["text_chars"],"preview":x["text_preview"][:350],"snippets":x["keyword_snippets"][:5]} for x in results]},ensure_ascii=False,indent=2))
