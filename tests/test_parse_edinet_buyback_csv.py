import importlib.util,tempfile,zipfile
from pathlib import Path
s=importlib.util.spec_from_file_location("p","scripts/parse_edinet_buyback_csv.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
txt="要素ID\t項目名\tコンテキストID\tユニットID\t単位\t小数点以下桁数\t値\ncustom:Shares\t取得株式数\tCurrentMonthDuration\tshares\t株\t0\t12000\ncustom:Amount\t取得金額\tCurrentMonthDuration\tJPY\t円\t0\t15000000\ncustom:Sales\t売上高\tCurrentYearDuration\tJPY\t円\t0\t999\n"
rows=m.parse_bytes(txt.encode("utf-16"),"S100TEST","XBRL_TO_CSV/test.csv")
assert len(rows)==3 and rows[0]["candidate_fields"]=="purchase_shares" and rows[1]["candidate_fields"]=="purchase_amount"
assert rows[0]["context_id"]=="CurrentMonthDuration" and rows[2]["semantic_status"]=="unclassified"
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/"S100TEST_csv.zip"
 with zipfile.ZipFile(p,"w") as z:z.writestr("XBRL_TO_CSV/test.csv",txt.encode("utf-16"))
 assert len(m.parse_zip(p))==3
print("PASS: UTF-16 TSV, context/unit preservation, semantic candidates, ZIP integrity")
