import re, json, pathlib, urllib.request, urllib.parse, sys
BASE="https://www.jpx.co.jp"
START=(2022,4)
END=(2026,12)
OUT=pathlib.Path("topix_probe"); OUT.mkdir(exist_ok=True)
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=40) as r: return r.read()
def clean(s): return re.sub(r"<[^>]+>"," ",s).replace("&nbsp;"," ").strip()
page=get(BASE+"/markets/statistics-equities/monthly/index.html").decode("utf-8","replace")
archives={2026:BASE+"/markets/statistics-equities/monthly/index.html"}
for value,label in re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>(.*?)</option>',page,re.I|re.S):
    m=re.search(r"(20\d{2})",clean(label))
    if m: archives[int(m.group(1))]=urllib.parse.urljoin(BASE,value)
pdfs={}
for year,url in sorted(archives.items()):
    if year<2022 or year>2026: continue
    html=get(url).decode("utf-8","replace")
    for href in re.findall(r'href=["\']([^"\']+\.pdf(?:#[^"\']*)?)["\']',html,re.I):
        m=re.search(r"03_sisu(\d{2})(\d{2})\.pdf",href,re.I)
        if not m: continue
        y=2000+int(m.group(1)); month=int(m.group(2))
        if START <= (y,month) <= END:
            pdfs[(y,month)]=urllib.parse.urljoin(BASE,href.split("#")[0])
if not pdfs: raise RuntimeError("No matching 03_sisu monthly PDFs found")
# Download two representative PDFs and inspect all page text to design robust table extraction.
samples=[]
for key in sorted(pdfs):
    if key in [(2022,4),(2026,10)]:
        raw=get(pdfs[key])
        fn=OUT/f"sample_{key[0]}{key[1]:02d}.pdf"; fn.write_bytes(raw)
        samples.append({"month":f"{key[0]}-{key[1]:02d}","url":pdfs[key],"bytes":len(raw),"file":str(fn)})
result={"archive_years":sorted(archives),"pdf_count":len(pdfs),"first_month":f"{min(pdfs)[0]}-{min(pdfs)[1]:02d}","last_month":f"{max(pdfs)[0]}-{max(pdfs)[1]:02d}","sample_pdfs":samples,"all_months":[f"{y}-{m:02d}" for y,m in sorted(pdfs)]}
(OUT/"pdf_inventory.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
