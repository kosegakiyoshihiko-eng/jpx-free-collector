from ocr_buyback_pdf import parse_cyberagent_ocr

ocr="""自己株式の取得状況及び取得終了に関するお知らせ
1. 取得した株式の種類 当社普通株式
2. 取得した株式の総数 4,357,800株
3. 株式の取得価額の総額 5,632,970,450円
（参考）
1. 本自己株式の取得に関する、2026年11月11日付の取締役会における決議内容
(2) 取得し得る株式の総数（上限） 10,000,000株
(3) 株式の取得価額の総額（上限） 120億円
2. 上記、取締役会決議に基づき取得した自己株式の累計（2026年12月16日現在）
(1) 取得した株式の総数 9,109,600株
(2) 株式の取得価額の総額 11,999,975,100円
"""
r=parse_cyberagent_ocr(ocr)
expected={"period_shares":4357800,"period_amount_yen":5632970450,
"resolution_limit_shares":10000000,"resolution_limit_amount_yen":12000000000,
"cumulative_shares":9109600,"cumulative_amount_yen":11999975100}
for k,v in expected.items():
    assert r[k] and r[k]["value"]==v,(k,v,r[k])
print("PASS: CyberAgent OCR golden values, six fields")

# OCR thousands separators may contain spaces between digit groups.
ocr_spaced="""自己株式の取得状況及び取得終了に関するお知らせ
2. 取得した株式の総数 4, 357, 800株
3. 株式の取得価額の総額 5, 632, 970, 450円
(参考)
1. 本自己株式の取得に関する取締役会決議内容
(2) 取得し得る株式の総数 (上限) 10, 000, 000株
(3) 株式の取得価額の総額 (上限) 120億円
2. 上記、取締役会決議に基づき取得した自己株式の累計
(1) 取得した株式の総数 9, 109, 600株
(2) 株式の取得価額の総額 11, 999, 975, 100円
"""
r=parse_cyberagent_ocr(ocr_spaced)
expected={"period_shares":4357800,"period_amount_yen":5632970450,
"resolution_limit_shares":10000000,"resolution_limit_amount_yen":12000000000,
"cumulative_shares":9109600,"cumulative_amount_yen":11999975100}
for k,v in expected.items(): assert r[k] and r[k]["value"]==v,(k,v,r[k])
print("PASS: OCR spaced thousands separators, six fields")


# PSM 6 and PSM 11 must be parsed separately; PSM 6's missing cumulative amount
# must not be filled with the monthly amount that appears earlier in PSM 11.
psm6="""取得した株式の総数 4,357,800株
株式の取得価額の総額 5,632,970,450円
(参考)
取得に関する取締役会決議内容
取得し得る株式の総数 10,000,000株
株式の取得価額の総額（上限）
取得した自己株式の泉計 (2026年12月16日現在の約定ベース)
取得した株式の総数 9,109,600株
株式の取得価額の総額
"""
psm11="""取得した株式の総数 4,357,800株
株式の取得価額の総額 5,632,970,450円
(参考)
取得に関する取締役会決議内容
取得し得る株式の総数 10,000,000株
株式の取得価額の総額（上限）120億円
取得した自己株式の泉計 (2026年12月16日現在の約定ベース)
取得した株式の総数 9,109,600株
株式の取得価額の総額 11,999,975,100円
"""
r=parse_cyberagent_ocr(psm6+"[OCR_PSM11]"+psm11)
assert r["period_amount_yen"]["value"]==5632970450,r
assert r["cumulative_amount_yen"]["value"]==11999975100,r
assert r["resolution_limit_amount_yen"]["value"]==12000000000,r
print("PASS: independent PSM layout parsing prevents cross-layout contamination")


# Actual CyberAgent TDnet PDF OCR capture (PDF SHA-256:
# a18ef6223f02d2514dcedc99e9463424c56bf6249be76ddf829ff60bd2b8ffb1).
# PSM 6 omits two table amounts; PSM 11 recovers them. Parse each layout
# independently, then merge only field-by-field.
actual_psm6="""2026年12月17日
株式会社サイバーエージェント
自己株式の取得状況及び取得終了に関するお知らせ
記
1. 取得した株式の種類 当社普通株式
2. 取得した株式の総数 4, 357, 800株
3. 株式の取得価額の総額 5, 632, 970, 450円
(参考)
1. 本自己株式の取得に関する、2026年11月11日付の取締役会における決議内容
(2) 取得し得る株式の総数 (上限) 10, 000, 000株
(3) 株式の取得価額の総額 (上限)
2. 上記、取締役会決議に基づき取得した自己株式の累計 (2026年12月16日現在の約定ベース)
(1) 取得した株式の総数 9, 109, 600株
(2) 株式の取得価額の総額
"""
actual_psm11="""2026年12月17日
株式会社サイベバーエージェン
自己株式の取得状況及び取得終了に関するお知らせ
取得 した株式の種類 当社普通株式
取得 した株式の総数 4, 357, 800株
株式の取得価額の総額 5, 632, 970, 450円
(参考)
本自己株式の取得に関する、2026年11月11日付の取締役会決議容
取得し得る株式の総数 (上限) 10, 000, 000株
株式の取得価額の総額 (上限) 120億円
上記、取締役会決議に基づき取得した自己株式の泉計
(2026年12月16日現在の約定ベース)
取得した株式の総数 9, 109, 600株
株式の取得価額の総額 11, 999, 975, 100円
"""
r=parse_cyberagent_ocr(actual_psm6+"[OCR_PSM11]"+actual_psm11)
actual_expected={"period_shares":4357800,"period_amount_yen":5632970450,
"resolution_limit_shares":10000000,"resolution_limit_amount_yen":12000000000,
"cumulative_shares":9109600,"cumulative_amount_yen":11999975100}
for k,v in actual_expected.items():
    assert r[k] and r[k]["value"]==v,(k,v,r[k])
print("PASS: actual CyberAgent OCR capture (source PDF SHA-256 pinned), six fields")
