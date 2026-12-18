import re, urllib.request, json
url="https://www.jpx.co.jp/markets/statistics-equities/monthly/index.html"
req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
with urllib.request.urlopen(req,timeout=30) as r:
    html=r.read().decode("utf-8",errors="replace")
opts=re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>(.*?)</option>',html,re.I|re.S)
links=re.findall(r'href=["\']([^"\']+\.pdf(?:#[^"\']*)?)["\'][^>]*',html,re.I)
result={
 "page_url":url,
 "html_bytes":len(html),
 "options":[{"value":v,"label":re.sub(r"<.*?>","",label).strip()} for v,label in opts],
 "pdf_links":[x for x in links if "03_sisu" in x][:100],
 "all_pdf_link_count":len(links),
 "note":"Discovery probe only. No PDF extraction yet."
}
print(json.dumps(result,ensure_ascii=False,indent=2))
open("topix_probe/monthly_archive_probe.json","w",encoding="utf-8").write(json.dumps(result,ensure_ascii=False,indent=2))
