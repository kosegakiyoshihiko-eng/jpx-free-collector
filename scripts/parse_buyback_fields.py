import re, unicodedata, json, pathlib, csv, hashlib
import pymupdf

OUT=pathlib.Path("buyback_parser_validation"); OUT.mkdir(exist_ok=True)

def normalize(text):
    text=unicodedata.normalize("NFKC",text).replace("\u3000"," ")
    text=text.replace("\r","\n")
    text=re.sub(r"[ \t]+"," ",text)
    text=re.sub(r"\n{2,}","\n",text)
    return text

def amount_yen(value, unit):
    n=float(value.replace(",",""))
    return n*{"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}.get(unit,1)

def find_value(section, labels, kind):
    t=normalize(section)
    pattern=r"([0-9][0-9,]*)\s*株" if kind=="shares" else r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)"
    for label in labels:
        pat=re.compile(re.escape(normalize(label))+r"[\s:：]*.{0,100}?"+pattern,re.S)
        m=pat.search(t)
        if m:
            value=float(m.group(1).replace(",","")) if kind=="shares" else amount_yen(m.group(1),m.group(2))
            a=max(0,m.start()-100); b=min(len(t),m.end()+100)
            return {"value":value,"raw":m.group(0),"evidence":t[a:b],"label":label}
    return None

def split_sections(text):
    t=normalize(text)
    marks=[m.start() for m in re.finditer(r"(?m)^\s*(?:(?:[IVX]+|[0-9]+)[\.．、)]\s*|\(?ご参考\)?\s*)",t)]
    if not marks: return [("whole_document",t)]
    marks=sorted(set(marks)); sections=[]
    if marks[0]>0: sections.append(("preamble",t[:marks[0]]))
    for i,start in enumerate(marks):
        end=marks[i+1] if i+1<len(marks) else len(t)
        chunk=t[start:end]
        head=" ".join(chunk.splitlines()[:3])[:180]
        sections.append((head,chunk))
    return sections

def parse(text):
    sections=split_sections(text)
    keys=["period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]
    out={k:None for k in keys}
    for heading,body in sections:
        h=normalize(heading+" "+body[:300])
        cumulative=bool(re.search(r"累計|累積",h))
        resolution=bool(re.search(r"決議内容|取締役会における決議|取得し得る|取得可能",h))
        period=bool(re.search(r"当月|取得状況|買付期間|取得結果|取得した株式",h)) and not cumulative and not resolution
        if cumulative:
            if out["cumulative_shares"] is None:
                out["cumulative_shares"]=find_value(body,["取得した株式の総数","買付株式数","取得株式数"],"shares")
            if out["cumulative_amount"] is None:
                out["cumulative_amount"]=find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
        elif resolution:
            if out["resolution_limit_shares"] is None:
                out["resolution_limit_shares"]=find_value(body,["取得し得る株式の総数","取得可能株式数","取得する株式の総数"],"shares")
            if out["resolution_limit_amount"] is None:
                out["resolution_limit_amount"]=find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
        elif period:
            if out["period_shares"] is None:
                out["period_shares"]=find_value(body,["取得した株式の総数","買付株式数","取得株式数"],"shares")
            if out["period_amount"] is None:
                out["period_amount"]=find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
    if len(sections)==1:
        out["period_shares"]=out["period_shares"] or find_value(text,["取得した株式の総数","買付株式数","取得株式数"],"shares")
        out["period_amount"]=out["period_amount"] or find_value(text,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
    return out

def main():
    files=sorted(OUT.glob("*.txt")); results=[]
    for p in files:
        raw=p.read_text(encoding="utf-8"); results.append({"file":p.name,"sha256_text":hashlib.sha256(raw.encode()).hexdigest(),"parsed":parse(raw)})
    (OUT/"parsed_fields.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=["file","period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]
    with (OUT/"parsed_fields.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for r in results:
            row={"file":r["file"]}
            for k in fields[1:]:
                v=r["parsed"][k]; row[k]=v["value"] if v else ""
            w.writerow(row)
    print(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
