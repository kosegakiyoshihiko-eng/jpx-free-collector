import importlib.util
spec=importlib.util.spec_from_file_location("parser","scripts/parse_buyback_fields.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
text="""I. 2026年11月における自己株式の取得状況
1. 取得した株式の総数 83,700 株
2. 株式の取得価額の総額 132,562,500 円
II. 取締役会決議に基づく累計取得状況
1. 取得した株式の総数 500,000 株
2. 株式の取得価額の総額 796,121,900 円
（ご参考）2026年5月11日開催の取締役会における決議内容
1. 取得し得る株式の総数 800,000 株（上限）
2. 株式の取得価額の総額 1,500,000,000 円（上限）
"""
x=mod.parse(text)
assert x["period_shares"]["value"]==83700,x
assert x["period_amount"]["value"]==132562500,x
assert x["cumulative_shares"]["value"]==500000,x
assert x["cumulative_amount"]["value"]==796121900,x
assert x["resolution_limit_shares"]["value"]==800000,x
assert x["resolution_limit_amount"]["value"]==1500000000,x
y=mod.find_value("買付総額 15 億円",["買付総額"],"amount")
assert y["value"]==1500000000,y
print("PASS: semantic section separation, six fields, unit conversion")
