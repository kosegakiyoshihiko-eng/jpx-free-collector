import importlib.util

spec = importlib.util.spec_from_file_location("parser", "scripts/parse_buyback_fields.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Cross Marketing: monthly actual amount appears before later board-resolution ceiling.
cross = """自己株式の取得状況及び取得終了に関するお知らせ
１．取得した株式の種類 当社普通株式
２．取得した株式の総数 85,900 株
３．取得価格の総額 46,077,800 円
４．取得期間 2026年12月１日～2026年12月17日
（参考）
１．自己株式取得に関する取締役会決議事項
(2) 取得する株式の総数 500,000 株（上限）
(3) 株式の取得価額の総額 300,000,000 円（上限）
２．上記決議に基づき取得した自己株式の累計
(1) 取得した株式の総数 500,000 株
(2) 取得価格の総額 282,534,600 円
"""
parsed = mod.parse(cross)
assert parsed["period_shares"]["value"] == 85900, parsed
assert parsed["period_amount"]["value"] == 46077800, parsed

# Keiwa: monthly actual section and full-period result section are in one disclosure.
keiwa = """自己株式の取得状況および取得終了ならびに自己株式の消却に関するお知らせ
１．自己株式の取得状況
（2）取得した株式の総数 103,200 株
（3）取得価額の総額 109,075,000 円
２．自己株式の取得結果
（2）取得した株式の総数 650,000 株
（3）株式の取得価額の総額 741,759,400 円
３．自己株式の消却
（2）消却する株式の総数 650,000 株
（ご参考）
１．取締役会決議内容
（2）取得し得る株式の総数 650,000 株（上限）
（3）株式の取得価額の総額 1,000,000,000 円（上限）
"""
parsed = mod.parse(keiwa)
assert parsed["period_shares"]["value"] == 103200, parsed
assert parsed["period_amount"]["value"] == 109075000, parsed
print("PASS: earliest evidence occurrence wins over later board limits/full-period amounts")
