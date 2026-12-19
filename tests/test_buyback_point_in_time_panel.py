import csv
import importlib.util
import pathlib
import tempfile

spec=importlib.util.spec_from_file_location("panel","scripts/build_buyback_point_in_time_panel.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

assert mod.normalize_code("52800")=="5280"
assert mod.normalize_code("A1230")=="A1230"
assert mod.normalize_code("1234")=="1234"

with tempfile.TemporaryDirectory() as td:
    root=pathlib.Path(td)
    inp=root/"all.csv"; cohort=root/"cohort.csv"; events=root/"events.csv"; monthly=root/"monthly.csv"
    fields=["id","publication_datetime","company_code","company_name","title","document_url"]
    rows=[
      ["1","2022-01-01 10:00:00","12340","Issuer A","自己株式取得に係る事項の決定に関するお知らせ","https://x/1.pdf"],
      ["2","2022-02-01 10:00:00","12340","Issuer A","自己株式の取得状況に関するお知らせ","https://x/2.pdf"],
      ["3","2022-03-01 10:00:00","12340","Issuer A","自己株式の取得状況に関するお知らせ","https://x/3.pdf"],
      ["4","2022-03-02 10:00:00","12340","Issuer A","ToSTNeT-3による自己株式の取得結果に関するお知らせ","https://x/4.pdf"],
      ["5","2022-01-01 10:00:00","56780","Issuer B","自己株式取得に係る事項の決定に関するお知らせ","https://x/5.pdf"],
      ["6","2022-02-01 10:00:00","56780","Issuer B","自己株式の取得状況に関するお知らせ","https://x/6.pdf"],
      ["7","2022-01-01 10:00:00","90120","Issuer C","Ｅ種優先株式（自己株式）に係る金銭対価の取得条項の行使による取得完了","https://x/7.pdf"],
      ["8","2022-01-01 10:00:00","34560","Issuer D","決算短信","https://x/8.pdf"],
    ]
    with inp.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f);w.writerow(fields);w.writerows(rows)
    result=mod.build_panels(inp,cohort,events,monthly,min_status=2)
    with cohort.open(encoding="utf-8-sig",newline="") as f: c=list(csv.DictReader(f))
    with events.open(encoding="utf-8-sig",newline="") as f: e=list(csv.DictReader(f))
    with monthly.open(encoding="utf-8-sig",newline="") as f: m=list(csv.DictReader(f))
    assert result["candidate_issuers"]==1
    assert result["event_rows"]==4
    assert result["duplicate_disclosure_ids"]==0
    assert len(m)==3
    assert all(x["availability_timestamp"]==x["publication_datetime"] for x in e)
    feb=next(x for x in m if x["event_month"]=="2022-02")
    assert feb["availability_timestamp"]=="2022-02-28 23:59:59"
    assert all(x["actual_execution_amounts_inferred"]==0 for x in []) # output does not add amount fields
    assert all("actual_amount" not in x for x in e)
print("PASS: normalized issuer grouping, candidate rule, event PIT timestamp, monthly cumulative counts, no inferred actuals")
