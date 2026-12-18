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
goldens={
 "1299451.txt":{"period_shares":199000,"period_amount":1021426800,"cumulative_shares":2106600,"cumulative_amount":11274072100,"resolution_limit_amount":13000000000},
 "1299453.txt":{"period_shares":2464900,"period_amount":6033102600,"cumulative_shares":2464900,"cumulative_amount":6033102600,"resolution_limit_shares":12000000,"resolution_limit_amount":25000000000},
 "1299454.txt":{"period_shares":153400,"period_amount":260499400,"cumulative_shares":665100,"cumulative_amount":1218536500,"resolution_limit_shares":2000000,"resolution_limit_amount":2500000000},
 "1299459.txt":{"period_shares":83700,"period_amount":132562500,"cumulative_shares":487600,"cumulative_amount":796121900,"resolution_limit_shares":800000,"resolution_limit_amount":1500000000},
 "1302073.txt":{"period_shares":223300,"period_amount":110758300,"resolution_limit_shares":400000,"resolution_limit_amount":160000000},
 "1302091.txt":{"period_shares":7041200,"period_amount":32654509581,"cumulative_shares":32893800,"cumulative_amount":160373023032,"resolution_limit_amount":300000000000},
 "1302107.txt":{"period_shares":236600,"period_amount":643042700,"cumulative_shares":2075000,"cumulative_amount":5915410500,"resolution_limit_shares":2075000,"resolution_limit_amount":6000000000}
}
base=pathlib.Path("buyback_parser_validation")
checked=0
for filename,fields in goldens.items():
    f=base/filename
    if not f.exists(): continue
    got=mod.parse(f.read_text(encoding="utf-8"))
    for key,value in fields.items():
        assert got[key] is not None and got[key]["value"]==value,(filename,key,value,got[key])
    checked+=1
assert checked==7, f"Expected 7 real-PDF golden files, checked {checked}"
print("PASS: fixtures + 7 actual TDnet PDF golden files")
