import re, unicodedata

def norm(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', s or ''))

def classify(title, text):
    t=norm(title+' '+text)
    if not text or not text.strip():
        return {'event_type':'image_or_unreadable_pdf','actual_execution_evidence':'not_assessable','reason':'テキスト抽出不能。OCRまたは別抽出方式が必要'}
    if re.search(r"[A-ZＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ]種優先株式", title) and ("取得条項" in title or "金銭対価" in title):
        return {'event_type':'preferred_share_redemption','actual_execution_evidence':'not_common_share_buyback','reason':'優先株式の取得条項に基づく取得。普通株式の任意自社株買い・市場買付アルファから分離する'}
    if '訂正' in title or '訂正' in t[:250]:
        return {'event_type':'correction_disclosure','actual_execution_evidence':'not_assessable','reason':'訂正開示。訂正対象の原資料と対で扱う'}
    if re.search(r"^[（(]?変更[）)]?|変更に関するお知らせ", title) and "自己株式" in t:
        return {'event_type':'change_disclosure','actual_execution_evidence':'not_new_execution','reason':'既存の決議・公開買付条件の変更。新規取得実績として二重計上しない'}
    if '公開買付けへの応募' in title or '応募結果' in title and '公開買付け' in title:
        return {'event_type':'shareholder_tender_offer_application','actual_execution_evidence':'not_issuer_buyback','reason':'保有株主側の応募・売却であり、発行会社自身の買付実績ではない'}
    if '公開買付け' in title and ('結果' in title or '取得終了' in title):
        return {'event_type':'issuer_tender_offer_result','actual_execution_evidence':'actual_result_reported','reason':'公開買付け結果。買付数・応募数・取得価額の結果欄を優先'}
    if '公開買付け' in title:
        return {'event_type':'issuer_tender_offer_announcement','actual_execution_evidence':'planned_only','reason':'公開買付けの決議・開始。買付予定数と実際の買付数を分離'}
    if re.search(r'tostnet\s*-\s*3', t, re.I):
        if any(k in title for k in ['取得結果','買付結果']) or ('取得した株式の総数' in t and '取得価額の総額' in t):
            return {'event_type':'tostnet_result','actual_execution_evidence':'actual_result_reported','reason':'ToSTNeT-3の約定・取得結果を含む'}
        return {'event_type':'tostnet_announcement','actual_execution_evidence':'planned_only','reason':'ToSTNeT-3の買付委託・予定。実際の約定前なので実績に計上しない'}
    if ("立会市場" in title or "市場買付" in title or "市場買い付け" in title) and any(k in title for k in ["開始","開始に関する","開始のお知らせ"]):
        return {'event_type':'ordinary_market_buyback_announcement','actual_execution_evidence':'planned_only','reason':'立会市場での市場買付開始。取得上限・予定額は実績に計上しない'}
    if ("市場買付" in title or "市場買い付け" in title or "立会市場" in title) and "取得した株式の総数" in t:
        return {'event_type':'market_buyback_status_or_result','actual_execution_evidence':'actual_result_reported','reason':'タイトルは市場買付だが本文に取得済株数がある。実績状況開示として扱う'}
    if any(k in title for k in ['取得状況','取得結果','取得終了']):
        return {'event_type':'market_buyback_status_or_result','actual_execution_evidence':'actual_result_reported','reason':'市場買付の状況・結果開示'}
    if any(k in title for k in ['取得に係る事項','取得に関するお知らせ','自己株式の取得']):
        return {'event_type':'buyback_resolution_or_announcement','actual_execution_evidence':'planned_only','reason':'決議・取得枠の開示。実績と混同しない'}
    return {'event_type':'other_or_review_required','actual_execution_evidence':'not_assessable','reason':'タイトル・本文から自動分類できず、人手確認が必要'}
