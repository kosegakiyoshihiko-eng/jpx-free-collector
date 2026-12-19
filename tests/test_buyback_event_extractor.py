from extract_buyback_events import extract_event

# Planned ToSTNeT: must never populate actual fields.
r=extract_event("自己株式の取得及び自己株式立会外買付取引（ToSTNeT-3）による自己株式の買付けに関するお知らせ",
"""３．取得の内容
（２）取得する株式の総数 6,426,700 株（上限）
（３）株式の取得価額の総額 2,500,000,000 円（上限）
（ご参考）2026年12月17日付取締役会決議内容""")
assert r["execution_status"]=="planned_only" and r["actual_shares"] is None and r["planned_shares"]["value"]==6426700,r

# Actual ToSTNeT result: only the result section contributes to actual fields.
r=extract_event("自己株式立会外買付取引（ToSTNeT-3）による自己株式の取得結果に関するお知らせ",
"""２．取得の内容
(2) 取得した株式の総数 1,050,000 株
(3) 取得価額の総額 2,880,150,000 円
（ご参考）
取得し得る株式の総数 1,450,000 株（上限）
取得価額の総額 4,350,000,000 円（上限）""")
assert r["execution_status"]=="actual_result_reported" and r["actual_shares"]["value"]==1050000 and r["actual_amount_yen"]["value"]==2880150000,r

# Tender offer result: take accepted purchase quantity, not tendered/offer limit; amount from completion section.
r=extract_event("自己株式の公開買付けの結果及び取得終了に関するお知らせ",
"""２．買付け等の結果
買付予定数 普通株式 711,621 株
応募数 普通株式 646,928 株
買付数 普通株式 646,928 株
Ⅱ．自己株式の取得終了について
（２）取得した株式の総数 646,928 株
（３）株式の取得価額の総額 1,111,422,304 円""")
assert r["event_type"]=="issuer_tender_offer_result" and r["actual_shares"]["value"]==646928 and r["actual_amount_yen"]["value"]==1111422304,r

# Shareholder's application into another company's tender offer is not issuer buyback.
r=extract_event("artience株式会社による自己株式の公開買付けへの応募結果に関するお知らせ","応募株式数 500,000 株")
assert r["execution_status"]=="not_issuer_buyback" and r["actual_amount_yen"] is None,r

# unreadable PDF must be flagged for OCR.
r=extract_event("自己株式の取得状況及び取得終了に関するお知らせ","")
assert r["execution_status"]=="ocr_required",r
print("PASS: 5 event-specific fixtures")

# Ordinary market-buyback result must be separated from reference limits.
r=extract_event("自己株式の取得結果及び取得終了に関するお知らせ",
"""取得の内容
（２）取得した株式の総数 106,100 株
（３）株式の取得価額の総額 120,837,900 円
（参考）自己株式の取得に関する決議内容
（２）取得し得る株式の総数 210,000 株
（３）株式の取得価額の総額 200,000,000 円（上限）""")
assert r["actual_shares"]["value"]==106100 and r["actual_amount_yen"]["value"]==120837900,r
print("PASS: ordinary market-buyback actual fields")

# Actual market-buyback disclosure: extract from the primary section, not the later board limit.
fixtures=[
 ("自己株式の取得結果及び取得終了に関するお知らせ",
  """取得の内容
（１）取得対象株式の種類 普通株式
（２）取得した株式の総数 106,100 株
（３）取得価額 120,837,900 円
（参考）
（２）取得し得る株式の総数 210,000 株
（３）株式の取得価額の総額 200,000,000 円（上限）""",106100,120837900),
 ("自己株式の取得状況および取得終了に関するお知らせ",
  """１．取得した株式の種類 当社普通株式
２．取得期間 2026年12月1日から2026年12月16日まで
３．取得した株式の総数 1,664,800 株
４．株式の取得価額の総額 4,939,470,600 円
５．取得方法 東京証券取引所における市場買付
（ご参考）
１．取締役会における決議内容
（３）株式の取得価額の総額 100億円（上限）""",1664800,4939470600),
 ("自己株式の取得状況及び取得終了に関するお知らせ",
  """２．取得した株式の総数
7,300 株
３．株式取得価額の総額
15,859,100 円
４．取得期間
2026年12月
（参考）
取得した株式の総数 437,600 株
株式取得価額の総額 999,964,600 円""",7300,15859100)
]
for title,body,shares,amount in fixtures:
    result=extract_event(title,body)
    assert result["actual_shares"] and result["actual_shares"]["value"]==shares,(title,result)
    assert result["actual_amount_yen"] and result["actual_amount_yen"]["value"]==amount,(title,result)
    assert not result["review_required"],(title,result)
print("PASS: 3 ordinary-market actual-result fixtures")

# Real TDnet PDF text may contain zero-width formatting marks between every Japanese character.
r=extract_event("自己株式立会外買付取引（ToSTNeT-3）による自己株式の取得結果及び取得終了に関するお知らせ",
"２．自己株式の取得結果\n取\u200b得\u200bの\u200b内\u200b容\n取\u200b得\u200bし\u200bた\u200b株\u200b式\u200bの\u200b総\u200b数\n100,000 株\n株\u200b式\u200bの\u200b取\u200b得\u200b価\u200b額\u200bの\u200b総\u200b額\n380,500,000 円")
assert r["actual_shares"] and r["actual_shares"]["value"]==100000,r
assert r["actual_amount_yen"] and r["actual_amount_yen"]["value"]==380500000,r
print("PASS: zero-width Unicode PDF text normalization")

# Yashima Electric ToSTNeT result: PyMuPDF reading order moves values after the issuer/title footer.
r=extract_event("自己株式の取得及び自己株式立会外買付取引(ToSTNeT-3)による自己株式の取得結果に関するお知らせ",
"""2 .
取得の内容
(1 ) 取得した株式の種類
当社普通株式
(2 ) 取得した株式の総数
(3 ) 株式取得価額の総額
(１株につき2,706円)
(4 ) 取得日
(5 ) 取得方法
東京証券取引所の自己株式立会外買付取引(ToSTNeT-3)
による買付け
（ご参考）自己株式の取得に関する決議内容
2026年12月17日
会社名
八洲電機株式会社
自己株式の取得及び自己株式立会外買付取引(ToSTNeT-3)による
自己株式の取得結果に関するお知らせ
記
60,000株
162,360,000円
2026年12月17日
80,000株""")
assert r["actual_shares"] and r["actual_shares"]["value"]==60000,r
assert r["actual_amount_yen"] and r["actual_amount_yen"]["value"]==162360000,r
print("PASS: Yashima real-PDF reading-order regression")


# Correction disclosures must never be treated as fresh actual executions.
r=extract_event("（訂正）「自己株式立会外買付取引（ToSTNeT-3）による自己株式の取得結果及び取得終了に関するお知らせ」の一部訂正について",
"訂正箇所：取得した株式の総数の記載を訂正")
assert r["event_type"]=="correction_disclosure"
assert r["execution_status"]=="not_assessable_correction"
assert r["actual_shares"] is None and r["actual_amount_yen"] is None,r
assert r["review_required"] is True,r
print("PASS: correction disclosure cannot create a new buyback execution")

# A planned ToSTNeT announcement without readable quantity/value is review-required.
r=extract_event("自己株式立会外買付取引（ToSTNeT-3）による自己株式の買付けに関するお知らせ",
"取得の内容\n取得する株式の総数\n（上限）")
assert r["execution_status"]=="planned_only" and r["review_required"] is True,r
print("PASS: incomplete planned disclosure is flagged for review")


# On-market purchase commencement is a plan, not an executed amount.
r=extract_event("立会市場における取引による自己株式の買付けの開始に関するお知らせ",
"""１．自己株式の買付けの内容
（１）取得対象株式の種類 当社普通株式
（２）取得し得る株式の総数 5,796,000 株（上限）
（３）株式の取得価額の総額 22,500,003,600 円（上限）
（４）取得開始日 2025年11月18日
（５）取得の方法 東京証券取引所の立会市場における取引による買付け
（ご参考）
取締役会決議 20,000,000 株（上限） 45,000,000,000 円（上限）""")
assert r["event_type"]=="ordinary_market_buyback_announcement" and r["execution_status"]=="planned_only",r
assert r["planned_shares"]["value"]==5796000 and r["planned_amount_yen"]["value"]==22500003600,r
assert r["actual_shares"] is None and r["actual_amount_yen"] is None,r
print("PASS: on-market buyback commencement is planned_only")

# A status notice reports actual monthly execution and a separate cumulative figure.
r=extract_event("自己株式の取得状況に関するお知らせ",
"""当社は自己株式の取得を実施いたしましたので、取得状況をお知らせいたします。
（１）取得対象株式の種類 当社普通株式
（２）取得した株式の総数 152,800 株
（３）株式の取得価額の総額 201,692,195 円
（４）取得期間 2024年６月３日から2024年６月28日まで
（ご参考）
取得した株式の総数 364,100 株
株式の取得価額の総額 477,635,185 円""")
assert r["event_type"]=="ordinary_market_buyback" and r["execution_status"]=="actual_result_reported",r
assert r["actual_shares"]["value"]==152800 and r["actual_amount_yen"]["value"]==201692195,r
print("PASS: ordinary market status actual fields")

# Tein actual monthly market purchase: title lacks 取得状況/取得結果, but PDF body is an actual status.
r=extract_event("自己株式の市場買付に関するお知らせ",
"""１．取得した株式の種類 当社普通株式
２．取得した株式の総数 18,700 株
３．株式取得価格の総額 7,748,100 円
４．取得期間 2026年２月１日～2026年２月28日（約定ベース）
５．取得方法 東京証券取引所における市場買付
（ご参考）
取得し得る株式の総数 200,000株を上限とする
株式の取得価額の総額 １億円を上限とする""")
assert r["event_type"]=="ordinary_market_buyback" and r["execution_status"]=="actual_result_reported",r
assert r["actual_shares"]["value"]==18700 and r["actual_amount_yen"]["value"]==7748100,r
assert r["planned_shares"] is None and r["planned_amount_yen"] is None,r
print("PASS: market-buyback monthly status notice with generic title")

# Kikkoman actual monthly purchase and cumulative actual must remain separate from decision limits.
r=extract_event("自己株式の取得状況及び取得終了に関するお知らせ",
"""１．買付期間 2022年３月１日から2022年３月31日まで（約定ベース）
２．買付株式数 78,800 株
３．買付総額 621,365,999 円
４．買付方法 東京証券取引所における市場買付
（ご参考）
取得する株式の総数 220万株（上限）
株式の取得価額の総額 10,000百万円（上限）
上記決議に基づき、2022年３月31日までに買付けた自己株式の累計
買付株式数 432,400 株
買付総額 3,123,421,974 円""")
assert r["actual_shares"] and r["actual_shares"]["value"]==78800,r
assert r["actual_amount_yen"] and r["actual_amount_yen"]["value"]==621365999,r
print("PASS: Kikkoman monthly purchase fields")

# Softcreate Holdings: market-buyback title with 買付株式数 / 買付総額 labels.
r=extract_event("自己株式の市場買付に関するお知らせ",
"""１．買付期間 2026年7月1日から2026年7月31日まで（約定ベース）
２．買付株式数 92,100 株
３．買付総額 186,548,100 円
４．買付方法 東京証券取引所における市場買付
（ご参考）
１．取締役会決議内容
取得する株式の総数 300,000 株（上限）
株式の取得価額の総額 500,000,000 円（上限）
２．上記決議に基づく累計
買付株式数 140,700 株
買付総額 268,622,200 円""")
assert r["event_type"]=="ordinary_market_buyback" and r["execution_status"]=="actual_result_reported",r
assert r["actual_shares"] and r["actual_shares"]["value"]==92100,r
assert r["actual_amount_yen"] and r["actual_amount_yen"]["value"]==186548100,r
assert r["planned_shares"] is None and r["planned_amount_yen"] is None,r
print("PASS: generic market-buyback title with 買付株式数 / 買付総額 labels")

# Contractual E-class preferred-share redemption is kept outside common-share buyback metrics.
r=extract_event('Ｅ種優先株式に係る金銭対価の取得条項の行使によるＥ種優先株式（自己株式）の取得完了に関するお知らせ','取得条項に基づき金銭を対価として取得')
assert r['event_type']=='preferred_share_redemption' and r['execution_status']=='excluded_from_common_share_buyback_alpha',r
assert r['actual_shares'] is None and r['actual_amount_yen'] is None,r
print('PASS: preferred-share redemption excluded from common-share buyback fields')
