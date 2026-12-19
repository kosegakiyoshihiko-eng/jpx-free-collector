import re, unicodedata, json, pathlib, csv, hashlib
import pymupdf

OUT=pathlib.Path("buyback_parser_validation")
OUT.mkdir(exist_ok=True)

def normalize(text):
    text=unicodedata.normalize("NFKC",text).replace("\u3000"," ")
    return re.sub(r"\s+"," ",text).strip()

def amount_yen(value,unit):
    return float(value.replace(",",""))*{"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}[unit]

def find_value(section,labels,kind):
    t=normalize(section)
    number=r"([0-9][0-9,]*)\s*(万株|千株|株)" if kind=="shares" else r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)"
    matches=[]
    for label in labels:
        labelpat=r"\s*".join(re.escape(ch) for ch in unicodedata.normalize("NFKC",label))
        m=re.search(labelpat+r".{0,120}?"+number,t)
        if m:
            matches.append((m.start(),-len(label),label,m))
    if not matches:
        return None
    _,_,label,m=min(matches,key=lambda x:(x[0],x[1]))
    value=float(m.group(1).replace(",",""))*({"株":1,"千株":1000,"万株":10000}[m.group(2)]) if kind=="shares" else amount_yen(m.group(1),m.group(2))
    return {"value":value,"raw":m.group(0),"label":label,"evidence":t[max(0,m.start()-100):min(len(t),m.end()+100)]}

def find_semantic_blocks(text):
    lines=text.splitlines()
    anchors=[]
    for i,line in enumerate(lines):
        s=normalize(line)
        if re.search(r"累計|累積",s) and re.search(r"自己株式|取得状況|取得",s):
            anchors.append((i,"cumulative"))
        elif "決議内容" in s and re.search(r"取締役会|決議",s):
            anchors.append((i,"resolution"))
        elif re.search(r"自己株式の取得状況|自己株式の取得結果|自己株式の取得.*取得終了",s):
            anchors.append((i,"period"))
    anchors=sorted(set(anchors))
    blocks={}
    pidx=next((i for i,k in anchors if k=="period"),None)
    if pidx is not None:
        end=min([i for i,k in anchors if i>pidx and k in ("cumulative","resolution")]+[len(lines)])
        blocks["period"]="\n".join(lines[pidx:end])
    for kind in ("cumulative","resolution"):
        idx=next((i for i,k in anchors if k==kind),None)
        if idx is not None:
            end=min([i for i,k in anchors if i>idx and k!=kind]+[len(lines)])
            blocks[kind]="\n".join(lines[idx:end])
    if "period" not in blocks:
        idx=next((i for i,line in enumerate(lines) if "取得状況" in normalize(line) or "取得結果" in normalize(line)),None)
        if idx is not None:
            end=min([i for i,k in anchors if i>idx and k in ("cumulative","resolution")]+[len(lines)])
            blocks["period"]="\n".join(lines[idx:end])
    return blocks

def parse(text):
    blocks=find_semantic_blocks(text)
    return {
      "period_shares":find_value(blocks.get("period",""),["取得した株式の総数","買付株式数","取得株式数"],"shares"),
      "period_amount":find_value(blocks.get("period",""),["株式の取得価額の総額","株式の取得価格の総額","取得価額の総額","取得価格の総額","買付総額"],"amount"),
      "cumulative_shares":find_value(blocks.get("cumulative",""),["取得した株式の総数","買付株式数","取得株式数"],"shares"),
      "cumulative_amount":find_value(blocks.get("cumulative",""),["株式の取得価額の総額","株式の取得価格の総額","取得価額の総額","取得価額の総数","取得価格の総額","買付総額"],"amount"),
      "resolution_limit_shares":find_value(blocks.get("resolution",""),["取得し得る株式の総数","取得可能株式数","取得する株式の総数"],"shares"),
      "resolution_limit_amount":find_value(blocks.get("resolution",""),["株式の取得価額の総額","株式の取得価格の総額","取得価額の総額","取得価格の総額","買付総額"],"amount")
    }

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
