import re, unicodedata, json, pathlib, csv, hashlib
import pymupdf

OUT=pathlib.Path("buyback_parser_validation"); OUT.mkdir(exist_ok=True)

def normalize(s):
    s=unicodedata.normalize("NFKC",s)
    s=s.replace("\u3000"," ")
    s=re.sub(r"[ \t]+"," ",s)
    return s

def find_labeled_value(text, labels, unit, exclude_context=None):
    # Preserve local text around each label as evidence. Handles labels split across PDF lines.
    t=normalize(text)
    for label in labels:
        pat=re.compile(re.escape(normalize(label))+r"[^\n]{0,100}?([0-9][0-9,]*(?:\.[0-9]+)?)\s*"+unit)
        for m in pat.finditer(t):
            start=max(0,m.start()-100); end=min(len(t),m.end()+100)
            context=t[start:end]
            if exclude_context and any(x in context for x in exclude_context):
                continue
            return {"value":float(m.group(1).replace(",","")),"raw":m.group(0),"evidence":context}
    return None

def parse(text):
    t=normalize(text)
    # Explicit labels are used; no inference from unlabeled figures.
    current_shares=find_labeled_value(t,["取得した株式の総数","買付株式数","取得株式数"],r"株")
    current_amount=find_labeled_value(t,["株式の取得価額の総額","取得価額の総額","買付総額"],r"円")
    cumulative_shares=find_labeled_value(t,["上記取締役会決議に基づき取得した自己株式の累計","取得した自己株式の累計"],r"株")
    cumulative_amount=find_labeled_value(t,["上記取締役会決議に基づき取得した自己株式の累計","取得価額の総額"],r"円",exclude_context=["上限"])
    resolution_limit=find_labeled_value(t,["取得し得る株式の総数","取得可能株式数"],r"株",exclude_context=["取得した"])
    resolution_amount=find_labeled_value(t,["株式の取得価額の総額","取得価額の総額"],r"円",exclude_context=["取得した","当月","累計"])
    return {"period_shares":current_shares,"period_amount":current_amount,
            "cumulative_shares":cumulative_shares,"cumulative_amount":cumulative_amount,
            "resolution_limit_shares":resolution_limit,"resolution_limit_amount":resolution_amount}

def main():
    files=sorted(OUT.glob("*.txt"))
    results=[]
    for p in files:
        text=p.read_text(encoding="utf-8")
        parsed=parse(text)
        results.append({"file":p.name,"sha256_text":hashlib.sha256(p.read_bytes()).hexdigest(),"parsed":parsed})
    (OUT/"parsed_fields.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    with (OUT/"parsed_fields.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=["file","period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"])
        w.writeheader()
        for r in results:
            row={"file":r["file"]}
            for k in ["period_shares","period_amount","cumulative_shares","cumulative_amount","resolution_limit_shares","resolution_limit_amount"]:
                v=r["parsed"][k]; row[k]=v["value"] if v else ""
            w.writerow(row)
    print(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
