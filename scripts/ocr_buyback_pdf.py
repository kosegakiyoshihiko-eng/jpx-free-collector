import pathlib, subprocess, tempfile, re, unicodedata
import fitz

def ocr_pdf(pdf_path, dpi=300, languages="jpn+eng"):
    version_proc = subprocess.run(
        ["tesseract", "--version"], capture_output=True, text=True, check=True
    )
    tesseract_version = (version_proc.stdout or version_proc.stderr).splitlines()[0].strip()
    doc=fitz.open(pdf_path)
    pages=[]
    with tempfile.TemporaryDirectory() as tmp:
        for i,page in enumerate(doc):
            pix=page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False)
            image=pathlib.Path(tmp)/f"page-{i+1}.png"
            pix.save(image)
            variants=[]
            for psm in (6,11):
                proc=subprocess.run(
                    ["tesseract",str(image),"stdout","-l",languages,"--psm",str(psm)],
                    capture_output=True,text=True,check=True
                )
                variants.append(proc.stdout)
            # Keep both layouts: PSM 6 reads body rows; PSM 11 often recovers tables.
            pages.append({"page":i+1,"psm6":variants[0],"psm11":variants[1],
                          "text":variants[0]+"\n[OCR_PSM11]\n"+variants[1]})
    return {"pages":pages,"text":"\n\n".join(p["text"] for p in pages),
            "engine":"tesseract","tesseract_version":tesseract_version,
            "languages":languages,"dpi":dpi,"psm":[6,11]}

def norm(s):
    s=unicodedata.normalize("NFKC",s or "")
    s=re.sub(r"[\u200b-\u200f\ufeff]","",s)
    s=re.sub(r"(?<=[,\d])\s+(?=[\d,])","",s)
    return re.sub(r"\s+"," ",s).strip()

def _value(text, label_patterns, unit_pattern):
    t=norm(text)
    for label in label_patterns:
        m=re.search(label+r"[^0-9]{0,100}([0-9][0-9,]*(?:\.[0-9]+)?)\s*("+unit_pattern+r")",t)
        if m:
            n=float(m.group(1).replace(",",""))
            unit=m.group(2)
            factor={"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000,"株":1,"千株":1000}
            return {"value":n*factor[unit],"raw":m.group(0),"unit":unit}
    return None

def _parse_cyberagent_ocr_single(text):
    # Explicitly split the three semantic areas; never use a resolution/cumulative value as monthly actual.
    t=norm(text)
    actual_start=t.find("取得した株式の総数")
    ref_start=t.find("(参考)")
    if ref_start<0:
        ref_start=t.find("本自己株式の取得に関する")
    cum_start=t.find("累計",ref_start if ref_start>=0 else 0)
    if cum_start<0:
        asof=t.find("現在の約定ベース",ref_start if ref_start>=0 else 0)
        if asof>=0:
            heading=t.rfind("取締役会決議に基づき取得した自己株式の",0,asof)
            cum_start=heading if heading>=0 else asof
    actual_block=t[actual_start:ref_start] if actual_start>=0 and ref_start>actual_start else t
    ref_block=t[ref_start:cum_start] if ref_start>=0 and cum_start>ref_start else t
    cum_block=t[cum_start:] if cum_start>=0 else t
    shares=_value(actual_block,[r"取得した株式の総数"],r"株")
    amount=_value(actual_block,[r"株式の取得価額の総額"],r"円")
    cap_shares=_value(ref_block,[r"取得し得る株式の総数"],r"株")
    cap_amount=_value(ref_block,[r"株式の取得価額の総額"],r"億円|円")
    cumulative_shares=_value(cum_block,[r"取得した株式の総数"],r"株")
    cumulative_amount=_value(cum_block,[r"株式の取得価額の総額"],r"円")
    return {"period_shares":shares,"period_amount_yen":amount,
            "resolution_limit_shares":cap_shares,"resolution_limit_amount_yen":cap_amount,
            "cumulative_shares":cumulative_shares,"cumulative_amount_yen":cumulative_amount}


def parse_cyberagent_ocr(text):
    # Parse PSM layouts independently to avoid cross-layout value contamination.
    if "[OCR_PSM11]" not in text:
        return _parse_cyberagent_ocr_single(text)
    psm6, psm11 = text.split("[OCR_PSM11]", 1)
    first = _parse_cyberagent_ocr_single(psm6)
    second = _parse_cyberagent_ocr_single(psm11)
    merged = {key: (first.get(key) or second.get(key)) for key in first}
    # PSM 11 is materially better at tabular reference/cumulative amounts.
    for key in ("resolution_limit_amount_yen","cumulative_amount_yen"):
        merged[key] = second.get(key) or first.get(key)
    return merged
