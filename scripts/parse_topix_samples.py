import csv, json, pathlib, re
import pymupdf

OUT = pathlib.Path("topix_probe")
OUT.mkdir(exist_ok=True)
PRICE_RE = re.compile(r"^\d{1,3}(?:,\d{3})*\.\d{2}$")
YEAR_RE = re.compile(r"^20\d{2}$")
MD_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})$")

def parse_first_page(pdf_path):
    doc = pymupdf.open(pdf_path)
    page = doc[0]
    words = sorted(page.get_text("words"), key=lambda w: (w[1], w[0]))
    width, height = page.rect.width, page.rect.height

    # Locate the English TOPIX header in the daily stock-index table.
    headers = [
        x for x in words
        if x[4].upper() == "TOPIX"
        and 0.18 * height < x[1] < 0.35 * height
        and x[0] < 0.35 * width
    ]
    if not headers:
        raise RuntimeError(f"TOPIX column header not found: {pdf_path}")
    header = min(headers, key=lambda x: x[0])
    target_x = (header[0] + header[2]) / 2

    groups = []
    for word in words:
        y = (word[1] + word[3]) / 2
        if not groups or abs(groups[-1][0] - y) > 2.8:
            groups.append([y, []])
        groups[-1][1].append(word)

    current_year, current_month, extracted = None, None, []
    for _, row_words in groups:
        row_words = sorted(row_words, key=lambda x: x[0])
        left_tokens = [x[4].strip() for x in row_words if x[0] < 0.15 * width]
        years = [t for t in left_tokens if YEAR_RE.fullmatch(t)]
        if years:
            current_year = int(years[-1])
            months = [int(t) for t in left_tokens if t.isdigit() and 1 <= int(t) <= 12]
            if months:
                current_month = months[-1]
            continue

        date = None
        md = next((MD_RE.fullmatch(t) for t in left_tokens if MD_RE.fullmatch(t)), None)
        if md:
            month, day = int(md.group(1)), int(md.group(2))
            current_month = month
            if current_year:
                date = (current_year, month, day)
        else:
            days = [int(t) for t in left_tokens if t.isdigit() and 1 <= int(t) <= 31]
            if days and current_year and current_month:
                date = (current_year, current_month, days[-1])
        if not date:
            continue

        candidates = []
        for word in row_words:
            center = (word[0] + word[2]) / 2
            if abs(center - target_x) <= 22 and PRICE_RE.fullmatch(word[4]):
                candidates.append((abs(center - target_x), float(word[4].replace(",", ""))))
        if not candidates:
            continue
        close = min(candidates, key=lambda x: x[0])[1]
        extracted.append((f"{date[0]:04d}-{date[1]:02d}-{date[2]:02d}", close))

    by_date = {}
    for date, close in extracted:
        if date in by_date and by_date[date] != close:
            raise RuntimeError(f"conflicting values for {date}: {by_date[date]} vs {close}")
        by_date[date] = close
    rows = sorted(by_date.items())
    return rows, {"pdf":str(pdf_path),"page_size":[width,height],"topix_header_x":target_x,"rows":len(rows)}

results = []
for filename in ["sample_202204.pdf", "sample_202610.pdf"]:
    rows, meta = parse_first_page(OUT / filename)
    if not rows:
        raise RuntimeError(f"No daily TOPIX rows extracted from {filename}")
    if any(not (100 <= close <= 10000) for _, close in rows):
        raise RuntimeError(f"Implausible TOPIX value in {filename}")
    with (OUT / filename.replace(".pdf", "_topix.csv")).open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.writer(f); writer.writerow(["Date","TOPIX_Close"]); writer.writerows(rows)
    results.append({"sample":filename.replace("sample_","").replace(".pdf",""),"first_date":rows[0][0],"last_date":rows[-1][0],"rows":len(rows),"first_close":rows[0][1],"last_close":rows[-1][1],**meta})

summary={"status":"PASS","results":results,"note":"Sample-only validation. Not yet the full-period daily dataset."}
(OUT/"topix_parser_sample_validation.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(summary,ensure_ascii=False,indent=2))
