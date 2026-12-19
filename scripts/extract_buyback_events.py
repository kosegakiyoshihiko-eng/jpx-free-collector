import re, unicodedata

def norm(s):
    s=unicodedata.normalize("NFKC", s or "")
    s=re.sub(r"[\u200b-\u200f\ufeff]","",s)
    s=re.sub(r"(?<=[,\d])\s+(?=[\d,])","",s)
    return re.sub(r"\s+", " ", s).strip()

def _number_after(text, labels, kind):
    t=norm(text)
    num=r"([0-9][0-9,]*)\s*(万株|千株|株)" if kind=="shares" else r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)"
    matches=[]
    for label in labels:
        labelpat=r"\s*".join(re.escape(ch) for ch in unicodedata.normalize("NFKC",label))
        m=re.search(labelpat+r"[^0-9]{0,80}"+num,t)
        if m:
            matches.append((m.start(),-len(label),label,m))
    if not matches:
        return None
    _,_,label,m=min(matches,key=lambda x:(x[0],x[1]))
    value=float(m.group(1).replace(",",""))
    if kind=="shares":
        value*= {"株":1,"千株":1000,"万株":10000}[m.group(2)]
    else:
        value*= {"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}[m.group(2)]
    return {"value":value,"raw":m.group(0),"label":label}

def _section(text, start_labels, stop_labels):
    lines=text.splitlines()
    start=None
    for i,line in enumerate(lines):
        if any(label in norm(line) for label in start_labels):
            start=i
            break
    if start is None:
        # Some TDnet result notices begin immediately with numbered result rows and
        # have no explicit "取得の内容" heading. In that case, use the body from line 0.
        start=0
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
    # Contractual redemption of preferred shares is not a common-share buyback event.
    if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式", title) and ("取得条項" in title or "金銭対価" in title):
        out.update(event_type="preferred_share_redemption",execution_status="excluded_from_common_share_buyback_alpha",review_required=False)
        return out
    # Corrections amend prior disclosures; they are not a new buyback execution event.
    if "訂正" in title or (re.search(r"^[（(]?変更[）)]?|変更に関するお知らせ", title) and "自己株式" in title):
        out.update(event_type="correction_disclosure" if "訂正" in title else "change_disclosure",execution_status="not_assessable_correction",review_required=True)
        return out
    if "公開買付けへの応募" in title or ("応募結果" in title and "公開買付け" in title):
        out.update(event_type="shareholder_application_not_issuer_buyback",execution_status="not_issuer_buyback",review_required=False)
        return out
    # Start notices for continuous on-market purchases are plans, not executions.
    if ("立会市場" in title or "市場買付" in title or "市場買い付け" in title) and any(k in title for k in ["開始","開始に関する","開始のお知らせ"]):
        sec=_section(text,["自己株式の買付けの内容","取得の内容","買付けの内容"],["（ご参考）","(ご参考)","ご参考"])
        shares=_number_after(sec,["取得し得る株式の総数","取得しうる株式の総数","取得する株式の総数","買付けし得る株式の総数"],"shares")
        amount=_number_after(sec,["株式の取得価額の総額","取得価額の総額","取得価格の総額"],"amount")
        out.update(event_type="ordinary_market_buyback_announcement",execution_status="planned_only",
                   planned_shares=shares,planned_amount_yen=amount,
                   review_required=not bool(shares or amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    if re.search(r"tostnet\s*-\s*3", title, re.I):
        if "結果" not in title:
            sec=_section(text,["取得の内容","取得に係る事項の内容"],["（ご参考）","(ご参考)","ご参考"])
            out.update(event_type="tostnet_announcement",execution_status="planned_only",
              planned_shares=_number_after(sec,["取得する株式の総数","取得しうる株式の総数","取得し得る株式の総数"],"shares"),
              planned_amount_yen=_number_after(sec,["株式の取得価額の総額","株式取得価額の総額","取得価額の総額","取得価格の総額"],"amount"),
              review_required=not bool(out["planned_shares"] or out["planned_amount_yen"]))
            out["evidence"]=[x for x in [out["planned_shares"],out["planned_amount_yen"]] if x]
            return out
        sec=_section(text,["取得の内容","取得結果","買付けの結果"],["（ご参考）","(ご参考)","ご参考"])
        shares=_number_after(sec,["取得した株式の総数","買付株式数","買付株数"],"shares")
        amount=_number_after(sec,["取得価額の総額","株式取得価額の総額","株式の取得価額の総額"],"amount")
        # Fallback for PDFs whose table values are emitted after the issuer/title footer.
        if not shares or not amount:
            title_pos=text.find("取得結果")
            tail=norm(text[title_pos:]) if title_pos >= 0 else ""
            if not shares:
                m=re.search(r"([0-9][0-9,]*)\s*株",tail)
                if m:
                    shares={"value":float(m.group(1).replace(",","")),"raw":m.group(0),"label":"result-title-tail"}
            if not amount:
                m=re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(億円|百万円|千円|万円|円)",tail)
                if m:
                    amount={"value":float(m.group(1).replace(",",""))*{"円":1,"千円":1000,"万円":10000,"百万円":1000000,"億円":100000000}[m.group(2)],"raw":m.group(0),"label":"result-title-tail"}
        out.update(event_type="tostnet_result",execution_status="actual_result_reported",
                   actual_shares=shares,actual_amount_yen=amount,
                   review_required=not bool(shares and amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    if "公開買付け" in title and ("結果" in title or "取得終了" in title):
        # Use the issuer's completed-acquisition section for actual shares and amount.
        # PDF table extraction can reorder columns and associate the planned quantity
        # with the "買付数" header. The completion section states the issuer's actual total.
        result_sec=_section(text,["自己株式の取得終了について","Ⅱ．自己株式の取得終了","Ⅱ.自己株式の取得終了"],["公開買付報告書の写し","（ご参考）","(ご参考)"])
        shares=_number_after(result_sec,["取得した株式の総数"],"shares")
        if not shares:
            table=_section(text,["買付け等を行った株券等の数"],["（２）あん分比例方式","(2) あん分比例方式","公開買付報告書の写し"])
            # The TDnet tender-result table is column-ordered: planned, excess, applied, bought.
            # Use the final numeric cell only when the explicit 買付数 header is present.
            if "買付数" in table:
                cells=re.findall(r"([0-9][0-9,]*)\s*株",norm(table))
                if cells:
                    shares={"value":float(cells[-1].replace(",","")),"raw":cells[-1]+"株","label":"買付数 table final cell"}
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
    if "自己株式の取得状況" in text and "自己株式の取得結果" in text:
        # Two distinct periods: current-month status and full-period final result.
        monthly=_section(text,["１．自己株式の取得状況","1.自己株式の取得状況"],["２．自己株式の取得結果","2.自己株式の取得結果"])
        final=_section(text,["２．自己株式の取得結果","2.自己株式の取得結果"],["３．自己株式の消却","（ご参考）","(ご参考)"])
        month_shares=_number_after(monthly,["取得した株式の総数"],"shares")
        month_amount=_number_after(monthly,["取得価額の総額","株式の取得価額の総額"],"amount")
        total_shares=_number_after(final,["取得した株式の総数"],"shares")
        total_amount=_number_after(final,["株式の取得価額の総額","取得価額の総額"],"amount")
        out.update(event_type="ordinary_market_buyback",execution_status="actual_result_reported",
                   actual_shares=month_shares,actual_amount_yen=month_amount,
                   total_shares=total_shares,total_amount_yen=total_amount,
                   review_required=not bool(month_shares and month_amount and total_shares and total_amount))
        out["evidence"]=[x for x in [month_shares,month_amount,total_shares,total_amount] if x]
        return out
    # Generic monthly market-purchase notices may use only "市場買付" in the title.
    if ("市場買付" in title or "市場買い付け" in title or "立会市場" in title) and any(k in text for k in ["取得した株式の総数","買付株式数","買付株数"]):
        sec=_section(text,["取得の内容","取得した株式の種類","取得した株式の総数","買付株式数","買付株数"],["（ご参考）","(ご参考)","ご参考"])
        shares=_number_after(sec,["取得した株式の総数","買付株式数","買付株数"],"shares")
        amount=_number_after(sec,["株式取得価格の総額","株式取得価額の総額","株式の取得価額の総額","取得価額の総額","取得価格の総額","買付総額","買付価額の総額"],"amount")
        out.update(event_type="ordinary_market_buyback",execution_status="actual_result_reported",
                   actual_shares=shares,actual_amount_yen=amount,
                   review_required=not bool(shares and amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    if any(k in title for k in ["取得状況","取得結果","取得終了"]):
        # Main result section ends before reference/board-resolution material.
        sec=_section(text,["取得の内容","取得状況","取得結果","取得終了について"],["（参考）","(参考)","（ご参考）","(ご参考)","ご参考","以上"])
        shares=_number_after(sec,["取得した株式の総数","取得した総数","買付株式数","取得株式数"],"shares")
        amount=_number_after(sec,["株式の取得価額の総額","株式取得価額の総額","取得価額の総額","取得価格の総額","取得総額","買付総額","取得価額","取得価格"],"amount")
        out.update(event_type="ordinary_market_buyback",execution_status="actual_result_reported",
                   actual_shares=shares,actual_amount_yen=amount,
                   review_required=not bool(shares and amount))
        out["evidence"]=[x for x in [shares,amount] if x]
        return out
    out.update(event_type="other_or_review_required")
    return out
