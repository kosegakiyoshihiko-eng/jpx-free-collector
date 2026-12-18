import re, unicodedata, json, pathlib, csv, hashlib
import pymupdf
OUT=pathlib.Path("buyback_parser_validation"); OUT.mkdir(exist_ok=True)

def normalize(text):
    text=unicodedata.normalize("NFKC",text).replace("\u3000"," ").replace("\r","\n")
    text=re.sub(r"[ \t]+"," ",text)
    return re.sub(r"\n{2,}","\n",text)

def amount_yen(value,unit):
    return float(value.replace(",",""))*{"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}[unit]

def find_value(section,labels,kind):
    t=re.sub(r"\\s+"," ",normalize(section))
    number=r"([0-9][0-9,]*)\s*株" if kind=="shares" else r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)"
    for label in labels:
        # Allow PDF line breaks within labels, e.g. "取得価額の\n総額".
        labelpat=r"\s*".join(re.escape(x) for x in normalize(label).split())
        pat=re.compile(labelpat+r"[^\n]{0,100}?"+number)
        m=pat.search(t)
        if m:
            val=float(m.group(1).replace(",","")) if kind=="shares" else amount_yen(m.group(1),m.group(2))
            return {"value":val,"raw":m.group(0),"label":label,"evidence":t[max(0,m.start()-100):min(len(t),m.end()+100)]}
    return None

def split_sections(text):
    t=normalize(text)
    # Split only on semantic section headings, not every numbered sub-item.
    patterns=[
      r"(?m)^\s*[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩIVX]+[\.．、]\s*",
      r"(?m)^\s*[（(]?ご参考[）)]?.{0,100}(?:決議内容|参考)",
      r"(?m)^\s*[0-9０-９]+[\.．、]\s*上記取締役会決議に基づき取得した自己株式の累計",
      r"(?m)^\s*[0-9０-９]+[\.．、]\s*取締役会決議に基づく累計取得状況",
      r"(?m)^\s*[0-9０-９]+[\.．、].{0,60}(?:累計|累積)取得状況",
      r"(?m)^\s*[0-9０-９]+[\.．、].{0,60}(?:取締役会|決議内容)"
    ]
    starts=set()
    for pat in patterns:
        starts.update(m.start() for m in re.finditer(pat,t))
    if not starts:return [("whole_document",t)]
    marks=sorted(starts); out=[]
    if marks[0]>0:out.append(("preamble",t[:marks[0]]))
    for i,s in enumerate(marks):
        e=marks[i+1] if i+1<len(marks) else len(t)
        chunk=t[s:e]; head=" ".join(chunk.splitlines()[:4])[:220]
        out.append((head,chunk))
    return out

def parse(text):
    sections=split_sections(text)
    out={k:None for k in ["period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]}
    for heading,body in sections:
        h=normalize(heading+" "+body[:500])
        is_cum=bool(re.search(r"累計|累積",h))
        is_res=bool(re.search(r"決議内容|取締役会における決議|取得し得る|取得可能",h))
        is_period=bool(re.search(r"取得状況|買付期間|取得結果|当月|取得終了",h)) and not is_cum and not is_res
        if is_cum:
            out["cumulative_shares"] = out["cumulative_shares"] or find_value(body,["取得した株式の総数","買付株式数","取得株式数"],"shares")
            out["cumulative_amount"] = out["cumulative_amount"] or find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
        elif is_res:
            out["resolution_limit_shares"] = out["resolution_limit_shares"] or find_value(body,["取得し得る株式の総数","取得可能株式数","取得する株式の総数"],"shares")
            out["resolution_limit_amount"] = out["resolution_limit_amount"] or find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
        elif is_period:
            out["period_shares"] = out["period_shares"] or find_value(body,["取得した株式の総数","買付株式数","取得株式数"],"shares")
            out["period_amount"] = out["period_amount"] or find_value(body,["株式の取得価額の総額","取得価額の総額","買付総額"],"amount")
    return out

def main():
    results=[]
    for p in sorted(OUT.glob("*.txt")):
        raw=p.read_text(encoding="utf-8")
        results.append({"file":p.name,"sha256_text":hashlib.sha256(raw.encode()).hexdigest(),"parsed":parse(raw)})
    (OUT/"parsed_fields.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    fields=["file","period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]
    with (OUT/"parsed_fields.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in results:
            row={"file":r["file"]}
            for k in fields[1:]:
                v=r["parsed"][k];row[k]=v["value"] if v else ""
            w.writerow(row)
    print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
