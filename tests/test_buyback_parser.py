import importlib.util, pathlib, sys
spec=importlib.util.spec_from_file_location("parser","scripts/parse_buyback_fields.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
cases=[
("period","当月取得株式数 199,000 株\n買付総額 1,021,426,800 円",199000,1021426800),
("current_and_limit","取得した株式の総数 236,600 株\n株式の取得価額の総額 643,042,700 円\n取得し得る株式の総数 2,075,000 株（上限）\n株式の取得価額の総額 6,000,000,000 円（上限）",236600,643042700),
("cumulative","取得した株式の総数 7,041,200 株\n株式の取得価額の総額 32,654,509,581 円\n上記取締役会決議に基づき取得した自己株式の累計\n取得した株式の総数 32,893,800 株\n株式の取得価額の総額 160,373,023,032 円",7041200,32654509581)
]
for name,text,shares,amount in cases:
    x=mod.parse(text)
    assert x["period_shares"] and x["period_shares"]["value"]==shares,(name,x)
    assert x["period_amount"] and x["period_amount"]["value"]==amount,(name,x)
print("PASS",len(cases),"synthetic label tests")
