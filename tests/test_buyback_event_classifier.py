from classify_buyback_disclosures import classify
cases=[
 ('自己株式の取得及び自己株式立会外買付取引（ToSTNeT-3）による自己株式の買付けに関するお知らせ','取得する株式の総数 2,800,000株（上限）','tostnet_announcement','planned_only'),
 ('自己株式立会外買付取引（ToSTNeT-3）による自己株式の取得結果に関するお知らせ','取得した株式の総数 1,050,000株 取得価額の総額 2,880,150,000円','tostnet_result','actual_result_reported'),
 ('自己株式の公開買付けの結果及び取得終了に関するお知らせ','買付予定数 応募数 買付数 取得価額の総額','issuer_tender_offer_result','actual_result_reported'),
 ('artience株式会社による自己株式の公開買付けへの応募結果に関するお知らせ','本公開買付けへの応募株式数 売却株式数','shareholder_tender_offer_application','not_issuer_buyback'),
 ('自己株式の取得状況及び取得終了に関するお知らせ','取得した株式の総数 45,800株','market_buyback_status_or_result','actual_result_reported'),
 ('立会市場における取引による自己株式の買付けの開始に関するお知らせ','取得し得る株式の総数 5,796,000株','ordinary_market_buyback_announcement','planned_only'),
 ('自己株式の市場買付に関するお知らせ','取得した株式の総数 18,700株 株式取得価格の総額 7,748,100円','market_buyback_status_or_result','actual_result_reported'),
 ('訂正 自己株式の取得結果','訂正内容','correction_disclosure','not_assessable'),
 ('自己株式の取得状況','', 'image_or_unreadable_pdf','not_assessable')]
for title,text,expected_type,expected_evidence in cases:
 r=classify(title,text)
 assert r['event_type']==expected_type,(title,r)
 assert r['actual_execution_evidence']==expected_evidence,(title,r)
print('PASS',len(cases),'event classification fixtures')
# Redemption of preferred shares under their contractual acquisition clause is not a common-share buyback.
r=classify('Ｅ種優先株式に係る金銭対価の取得条項の行使によるＥ種優先株式（自己株式）の取得完了に関するお知らせ','取得条項に基づき金銭を対価として取得')
assert r['event_type']=='preferred_share_redemption' and r['actual_execution_evidence']=='not_common_share_buyback',r
print('PASS: preferred-share redemption is separated from ordinary buyback')

