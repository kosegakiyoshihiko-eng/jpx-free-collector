import importlib.util,tempfile,zipfile
from pathlib import Path
s=importlib.util.spec_from_file_location("p","scripts/parse_edinet_buyback_csv.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
txt="要素ID\t項目名\tコンテキストID\t相対年度\t連結・個別\t期間・時点\tユニットID\t単位\t値\ncustom:Shares\t取得株式数\tCurrentMonthDuration\t当期\t個別\t期間\tshares\t株\t12000\ncustom:Amount\t取得金額\tCurrentMonthDuration\t当期\t個別\t期間\tJPY\t円\t15000000\ncustom:Sales\t売上高\tCurrentYearDuration\t当期\t連結\t期間\tJPY\t円\t999\n"
rows=m.parse_csv_bytes(txt.encode("utf-16"),"S100TEST","XBRL_TO_CSV/test.csv")
assert len(rows)==3 and rows[0]["candidate_fields"]=="purchase_shares"
assert rows[0]["context_class"]=="current_month_candidate"
assert rows[2]["context_class"]=="current_year_candidate" and rows[2]["semantic_status"]=="unclassified"
assert rows[1]["ユニットID"]=="JPY" and rows[1]["値"]=="15000000"
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/"S100TEST_csv.zip"
 with zipfile.ZipFile(p,"w") as z:z.writestr("XBRL_TO_CSV/test.csv",txt.encode("utf-16"))
 assert len(m.parse_zip(p))==3
print("PASS: official nine columns, UTF-16 TSV, context metadata, candidate-only semantics, ZIP integrity")
