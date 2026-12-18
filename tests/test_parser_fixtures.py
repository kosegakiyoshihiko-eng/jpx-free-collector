import importlib.util, pathlib
spec=importlib.util.spec_from_file_location("parser","scripts/parse_buyback_fields.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
fixture="""Ⅰ．2026年11月における自己株式の取得状況
１．取得した株式の総数 83,700 株
２．株式の取得価額の総額 132,562,500 円
Ⅱ．取締役会決議に基づく累計取得状況
１．取得した株式の総数 500,000 株
２．株式の取得価額の総額 796,121,900 円
（ご参考）2026年5月11日開催の取締役会における決議内容
１．取得し得る株式の総数 800,000 株（上限）
２．株式の取得価額の総額 1,500,000,000 円（上限）
"""
x=mod.parse(fixture)
expected={"period_shares":83700,"period_amount":132562500,"cumulative_shares":500000,"cumulative_amount":796121900,"resolution_limit_shares":800000,"resolution_limit_amount":1500000000}
for k,v in expected.items(): assert x[k] and x[k]["value"]==v,(k,v,x[k])
assert mod.find_value("買付総額 15 億円",["買付総額"],"amount")["value"]==1500000000
assert mod.find_value("自己株式の取得状況\n３．株式の取得価額の\n総額 12,345,000 円",["株式の取得価額の総額"],"amount")["value"]==12345000
assert mod.find_value("取得価格の総額 260,499,400 円",["株式の取得価格の総額","取得価格の総額"],"amount")["value"]==260499400
print("PASS: synthetic fixtures only; real-PDF golden tests run in the parser validation workflow")
