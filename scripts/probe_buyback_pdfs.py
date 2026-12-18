import json, pathlib, re, urllib.request, hashlib
import pymupdf

OUT=pathlib.Path("buyback_pdf_probe"); OUT.mkdir(exist_ok=True)
SAMPLES=[
 {"id":"marubeni_progress_20220401","company":"丸紅","code":"8002","kind":"progress","url":"https://www.release.tdnet.info/inbs/140120220401515751.pdf"},
 {"id":"fujikoshi_resolution_20220401","company":"不二越","code":"6474","kind":"resolution","url":"https://www.release.tdnet.info/inbs/140120220330513592.pdf"},
 {"id":"star_mica_tostnet_announce_20220404","company":"スター・マイカHD","code":"2975","kind":"tostnet_announce","url":"https://www.release.tdnet.info/inbs/140120220404517304.pdf"},
 {"id":"star_mica_tostnet_result_20220405","company":"スター・マイカHD","code":"2975","kind":"tostnet_result","url":"https://www.release.tdnet.info/inbs/140120220405517501.pdf"},
 {"id":"renesas_tender_offer_20220427","company":"ルネサス","code":"6723","kind":"tender_offer","url":"https://www.release.tdnet.info/inbs/140120220427529410.pdf"},
]
results=[]
for s in SAMPLES:
    dest=OUT/(s["id"]+".pdf")
    req=urllib.request.Request(s["url"],headers={"User-Agent":"Mozilla/5.0","Accept":"application/pdf"})
    with urllib.request.urlopen(req,timeout=45) as r:
        data=r.read()
    if not data.startswith(b"%PDF"):
        raise RuntimeError(f"Not a PDF: {s['id']} content-type/bytes={data[:20]!r}")
    dest.write_bytes(data)
    doc=pymupdf.open(dest)
    text="\n".join(p.get_text("text") for p in doc)
    (OUT/(s["id"]+".txt")).write_text(text,encoding="utf-8")
    # Record numeric tokens and contextual snippets, do not claim these are parsed financial facts.
    patterns=["取得","買付","取得株式","取得株数","取得価額","取得金額","上限","累計","当月","消却","公開買付"]
    snippets=[]
    lines=text.splitlines()
    for i,line in enumerate(lines):
        if any(k in line for k in patterns):
            snippets.append(" | ".join(x.strip() for x in lines[max(0,i-1):min(len(lines),i+3)] if x.strip()))
    results.append({**s,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"pages":len(doc),
                    "text_chars":len(text),"has_text":len(text.strip())>0,"text_preview":text[:1600],
                    "keyword_snippets":snippets[:30]})
summary={"status":"PASS","samples":results,
 "note":"PDF download and text extraction test only. Amount/share extraction is not yet validated; snippets are evidence for designing the parser."}
(OUT/"sample_pdf_extraction_report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"status":summary["status"],"samples":[{"id":x["id"],"bytes":x["bytes"],"pages":x["pages"],"text_chars":x["text_chars"],"sha256":x["sha256"],"preview":x["text_preview"][:500],"snippets":x["keyword_snippets"][:8]} for x in results]},ensure_ascii=False,indent=2))
