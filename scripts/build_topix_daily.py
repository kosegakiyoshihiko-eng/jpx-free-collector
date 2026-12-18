import csv, datetime as dt, json, pathlib, re, time, urllib.parse, urllib.request
import pymupdf

BASE = "https://www.jpx.co.jp"
START = dt.date(2022, 4, 4)
OUT = pathlib.Path("topix_daily")
OUT.mkdir(exist_ok=True)
PRICE_RE = re.compile(r"^\d{1,3}(?:,\d{3})*\.\d{2}$")
YEAR_RE = re.compile(r"^20\d{2}$")
MD_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})$")

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; JPXResearch/1.0)"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                return res.read()
        except Exception as e:
            last = e
            time.sleep(2 ** attempt)
    raise last

def strip_tags(s):
    return re.sub(r"<[^>]+>", " ", s).replace("&nbsp;", " ").strip()

def discover_pdfs():
    html = get(BASE + "/markets/statistics-equities/monthly/index.html").decode("utf-8", "replace")
    archives = {2026: BASE + "/markets/statistics-equities/monthly/index.html"}
    for value, label in re.findall(r'<option[^>]*value=["\']([^"\']+)["\'][^>]*>(.*?)</option>', html, re.I | re.S):
        match = re.search(r"(20\d{2})", strip_tags(label))
        if match:
            archives[int(match.group(1))] = urllib.parse.urljoin(BASE, value)
    pdfs = {}
    for year, page_url in sorted(archives.items()):
        if year < 2022 or year > 2026:
            continue
        page = get(page_url).decode("utf-8", "replace")
        for href in re.findall(r'href=["\']([^"\']+\.pdf(?:#[^"\']*)?)["\']', page, re.I):
            match = re.search(r"03_sisu(\d{2})(\d{2})\.pdf", href, re.I)
            if not match:
                continue
            y, month = 2000 + int(match.group(1)), int(match.group(2))
            if (y, month) >= (2022, 4):
                pdfs[(y, month)] = urllib.parse.urljoin(BASE, href.split("#")[0])
    if not pdfs:
        raise RuntimeError("No JPX monthly stock-index PDFs discovered")
    return pdfs, archives

def parse_pdf(path):
    doc = pymupdf.open(path)
    page = doc[0]
    words = sorted(page.get_text("words"), key=lambda w:(w[1],w[0]))
    width, height = page.rect.width, page.rect.height
    headers = [x for x in words if x[4].upper()=="TOPIX" and 0.18*height < x[1] < 0.35*height and x[0] < 0.35*width]
    if not headers:
        raise RuntimeError(f"TOPIX header not found: {path}")
    header = min(headers,key=lambda x:x[0])
    target_x=(header[0]+header[2])/2
    groups=[]
    for word in words:
        y=(word[1]+word[3])/2
        if not groups or abs(groups[-1][0]-y)>2.8:
            groups.append([y,[]])
        groups[-1][1].append(word)
    current_year=current_month=None
    found=[]
    for _, row_words in groups:
        row_words=sorted(row_words,key=lambda x:x[0])
        left=[x[4].strip() for x in row_words if x[0]<0.15*width]
        years=[t for t in left if YEAR_RE.fullmatch(t)]
        if years:
            current_year=int(years[-1])
            months=[int(t) for t in left if t.isdigit() and 1<=int(t)<=12]
            if months: current_month=months[-1]
            continue
        date=None
        md=next((MD_RE.fullmatch(t) for t in left if MD_RE.fullmatch(t)),None)
        if md:
            month,day=int(md.group(1)),int(md.group(2))
            current_month=month
            if current_year: date=(current_year,month,day)
        else:
            days=[int(t) for t in left if t.isdigit() and 1<=int(t)<=31]
            if days and current_year and current_month:
                date=(current_year,current_month,days[-1])
        if not date: continue
        try: d=dt.date(*date)
        except ValueError: continue
        if d<START: continue
        candidates=[]
        for word in row_words:
            center=(word[0]+word[2])/2
            if abs(center-target_x)<=22 and PRICE_RE.fullmatch(word[4]):
                candidates.append((abs(center-target_x),float(word[4].replace(",",""))))
        if not candidates: continue
        found.append((d,min(candidates,key=lambda x:x[0])[1]))
    by_date={}
    for d,v in found:
        if d in by_date and by_date[d]!=v:
            raise RuntimeError(f"Conflicting TOPIX values on {d}: {by_date[d]} / {v}")
        by_date[d]=v
    return sorted(by_date.items())

pdfs, archives=discover_pdfs()
all_rows=[]
month_results=[]
for (year,month),url in sorted(pdfs.items()):
    raw=get(url)
    pdf=OUT/f"jpx_monthly_{year}{month:02d}.pdf"
    pdf.write_bytes(raw)
    rows=parse_pdf(pdf)
    # Validate each monthly PDF contributes only dates belonging to its month.
    bad=[(d,v) for d,v in rows if (d.year,d.month)!=(year,month)]
    if bad:
        raise RuntimeError(f"Out-of-month dates in {year}-{month:02d}: {bad[:3]}")
    if not rows:
        raise RuntimeError(f"No daily TOPIX rows extracted for {year}-{month:02d}")
    all_rows.extend(rows)
    month_results.append({"month":f"{year}-{month:02d}","pdf_bytes":len(raw),"rows":len(rows),"first_date":rows[0][0].isoformat(),"last_date":rows[-1][0].isoformat(),"url":url})

all_rows.sort(key=lambda x:x[0])
if len({d for d,_ in all_rows})!=len(all_rows):
    raise RuntimeError("Duplicate daily dates across monthly PDFs")
if any(v<=0 for _,v in all_rows):
    raise RuntimeError("Non-positive TOPIX close")
with (OUT/"topix_daily.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f); w.writerow(["Date","TOPIX_Close"]); w.writerows((d.isoformat(),f"{v:.2f}") for d,v in all_rows)
summary={
 "status":"PASS",
 "source":"JPX official monthly statistical PDFs, table 3-1",
 "period_start":all_rows[0][0].isoformat(),
 "period_end":all_rows[-1][0].isoformat(),
 "daily_rows":len(all_rows),
 "months_downloaded":len(month_results),
 "first_month":month_results[0]["month"],
 "last_month":month_results[-1]["month"],
 "unique_dates":len(set(d for d,_ in all_rows)),
 "duplicate_dates":0,
 "months":month_results,
 "limitations":"JPX monthly PDF archive availability determines the latest date. Daily values are parsed from published PDFs; original PDFs are retained in the artifact for audit."
}
(OUT/"manifest.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in summary.items() if k!="months"},ensure_ascii=False,indent=2))
