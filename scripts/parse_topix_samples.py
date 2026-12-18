import csv, json, pathlib, re, sys
import fitz

OUT = pathlib.Path("topix_probe")
OUT.mkdir(exist_ok=True)
PRICE_RE = re.compile(r"^\\d{1,3}(?:,\\d{3})*\\.\\d{2}$")
YEAR_RE = re.compile(r"^20\\d{2}$")
MD_RE = re.compile(r"^(\\d{1,2})\\.(\\d{1,2})$")

def parse_first_page(pdf_path):
    doc = fitz.open(pdf_path)
    page = doc[0]
    words = sorted(page.get_text("words"), key=lambda w: (w[1], w[0]))
    w, h = page.rect.width, page.rect.height

    # Locate the first English TOPIX header in the stock-price-index header band.
    headers = [x for x in words if x[4].upper() == "TOPIX" and 0.18*h < x[1] < 0.35*h and x[0] < 0.35*w]
    if not headers:
        raise RuntimeError(f"TOPIX column header not found: {pdf_path}")
    header = min(headers, key=lambda x: x[0])
    target_x = (header[0] + header[2]) / 2

    # Group words into visual rows using PDF coordinates.
    groups = []
    for word in words:
        y = (word[1] + word[3]) / 2
        if not groups or abs(groups[-1][0] - y) > 2.8:
            groups.append([y, []])
        groups[-1][1].append(word)

    current_year = None
    current_month = None
    rows = []
    for y, ws in groups:
        ws = sorted(ws, key=lambda x: x[0])
        left = [x for x in ws if x[0] < 0.15*w]
        tokens = [x[4].strip() for x in left]
        year_tokens = [t for t in tokens if YEAR_RE.fullmatch(t)]
        if year_tokens:
            current_year = int(year_tokens[-1])
            # A year/month summary row has year and a separate integer month token.
            ints = [int(t) for t in tokens if t.isdigit() and 1 <= int(t) <= 12]
            if ints:
                current_month = ints[-1]
            continue

        date = None
        md = next((MD_RE.fullmatch(t) for t in tokens if MD_RE.fullmatch(t)), None)
        if md:
            month, day = int(md.group(1)), int(md.group(2))
            current_month = month
            if current_year:
                date = (current_year, month, day)
        else:
            day_tokens = [int(t) for t in tokens if t.isdigit() and 1 <= int(t) <= 31]
            if day_tokens and current_year and current_month:
                date = (current_year, current_month, day_tokens[-1])

        if not date:
            continue
        price_words = []
        for x in ws:
            center = (x[0] + x[2]) / 2
            t = x[4].replace(",", "")
            if abs(center - target_x) <= 22 and PRICE_RE.fullmatch(x[4]):
                price_words.append((abs(center-target_x), float(t)))
        if not price_words:
            continue
        price = min(price_words, key=lambda x:x[0])[1]
        rows.append((f"{date[0]:04d}-{date[1]:02d}-{date[2]:02d}", price))

    # Remove duplicate visual rows only if they are exact duplicate date/price pairs.
    dedup = {}
    for d, p in rows:
        if d in dedup and dedup[d] != p:
            raise RuntimeError(f"conflicting values for {d}: {dedup[d]} vs {p}")
        dedup[d] = p
    return sorted(dedup.items()), {"pdf":str(pdf_path),"page_size":[w,h],"topix_header_x":target_x,"rows":len(dedup)}

results=[]
for fn in ["sample_202204.pdf","sample_202610.pdf"]:
    path=OUT/fn
    rows, meta=parse_first_page(path)
    expected_month=fn.replace("sample_","").replace(".pdf","")
    if not rows:
        raise RuntimeError(f"No daily TOPIX rows extracted from {fn}")
    if any(not (100 <= p <= 10000) for _,p in rows):
        raise RuntimeError(f"implausible TOPIX value in {fn}")
    csvpath=OUT/(fn.replace(".pdf","_topix.csv"))
    with csvpath.open("w",newline="",encoding="utf-8-sig") as f:
        wr=csv.writer(f); wr.writerow(["Date","TOPIX_Close"]); wr.writerows(rows)
    results.append({"sample":expected_month,"first_date":rows[0][0],"last_date":rows[-1][0],"rows":len(rows),"first_close":rows[0][1],"last_close":rows[-1][1],**meta})
summary={"status":"PASS","results":results,"note":"Coordinate-based sample parser; sample-only validation, not yet full-period dataset."}
(OUT/"topix_parser_sample_validation.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
