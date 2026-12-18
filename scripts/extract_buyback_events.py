import re, unicodedata

def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s or "")).strip()

def _number_after(text, labels, kind):
    t=norm(text)
    num=r"([0-9][0-9,]*)\s*株" if kind=="shares" else r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)"
    for label in labels:
        labelpat=r"\s*".join(re.escape(ch) for ch in unicodedata.normalize("NFKC",label))
        m=re.search(labelpat+r"[^0-9]{0,80}"+num,t)
        if m:
            value=float(m.group(1).replace(",",""))
            if kind=="amount":
                value*= {"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}[m.group(2)]
            return {"value":value,"raw":m.group(0),"label":label}
    return None

def _section(text, start_labels, stop_labels):
    lines=text.splitlines()
    start=None
    for i,line in enumerate(lines):
        if any(label in norm(line) for label in start_labels):
            start=i
            break
    if start is None:
        return ""
    end=len(lines)
    for i in range(start+1,len(lines)):
        if any(label in norm(lines[i]) for label in stop_labels):
            end=i
            break
    return "\n".join(lines[start:end])

def extract_event(title,text):
    title=norm(title); text=text or ""
    out={"event_type":"unclassified","execution_status":"not_assessable",
         "actual_shares":None,"actual_amount_yen":None,"planned_shares":None,
         "planned_amount_yen":None,"evidence":[],"review_required":True}
    if not text.strip():
        out.update(event_type="unreadable_pdf",execution_status="ocr_required")
        return out
    if "公開買付けへの応募" in title or ("応募結果" in title and "公開買付け" in title):
        out.update(event_type="shareholder_application_not_issuer_buyback",execution_status="not_issuer_buyback",review_required=False)
        return out
    if "ToSTNeT-3" in title or "ＴｏＳＴＮｅＴ－３" in title:
        if "結果" not in title:
            sec=_section(text,["取得の内容","取得に係る事項の内容"],["（ご参考）","(ご参考)","ご参考"])
            out.update(event_type="tostnet_announcement",execution_status="planned_only",
              planned_shares=_number_after(sec,["取得する株式の総数","取得しうる株式の総数","取得し得る株式の総数"],"shares"),
              planned_amount_yen=_number_after(sec,["株式の取得価額の総額","株式取得価額の総額","取得価額の総額"],"amount"),
              review_required=False)
            out["evidence"]=[x for x in [out["planned_shares"],out["planned_amount_yen"]] if x]
            return out
        sec=_section(text,["取得の内容","取得結果","買付けの結果"],["（ご参考）","(ご参考)","ご参考"])
        shares=_number_after(sec,["取得した株式の総数","買付株式数","買付株数"],"shares")
        amount=_number_after(sec,["取得価額の総額","株式取得価額の総額","株式の取得価額の総額"],"amount")
        out.update(event_type="tostnet_result",execution_status="actual_result_reported",
                   actual_shares=shares,actual_amount_yen=amount,
                   review_required=not bool(shares and amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    if "公開買付け" in title and ("結果" in title or "取得終了" in title):
        table=_section(text,["買付け等の結果","買付け等を行った株券等の数"],["（２）あん分比例","(2) あん分比例","公開買付報告書"])
        # In the offer-result table, "買付予定数" is a different field from "買付数".
        # Require the exact result-row label followed by the security type.
        shares_match=re.search(r"買付数\\s*普通株式\\s*([0-9][0-9,]*)\\s*株",norm(table))
        shares={"value":float(shares_match.group(1).replace(",","")),"raw":shares_match.group(0),"label":"買付数"} if shares_match else None
        result_sec=_section(text,["Ⅱ．自己株式の取得終了","Ⅱ.自己株式の取得終了","自己株式の取得終了について"],["公開買付報告書の写し","以上"])
        amount=_number_after(result_sec,["株式の取得価額の総額","取得価額の総額","取得総額"],"amount")
        out.update(event_type="issuer_tender_offer_result",execution_status="actual_result_reported",
                   actual_shares=shares,actual_amount_yen=amount,
                   review_required=not bool(shares and amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    if "公開買付け" in title:
        out.update(event_type="issuer_tender_offer_announcement",execution_status="planned_only")
        sec=_section(text,["買付け等の概要","取得に係る事項の内容"],["買付け等の結果","（ご参考）"])
        out["planned_shares"]=_number_after(sec,["買付予定数","取得する株式の総数","買付予定株式数"],"shares")
        out["evidence"]=[x for x in [out["planned_shares"]] if x]
        return out
    if any(k in title for k in ["取得状況","取得結果","取得終了"]):
        out.update(event_type="ordinary_market_buyback",execution_status="actual_result_reported")
        return out
    out.update(event_type="other_or_review_required")
    return out
