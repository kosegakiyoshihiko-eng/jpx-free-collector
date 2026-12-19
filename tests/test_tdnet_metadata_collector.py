import datetime as dt, importlib.util, pathlib, tempfile, os, sys
spec=importlib.util.spec_from_file_location("collector","scripts/collect_tdnet_buybacks.py")
mod=importlib.util.module_from_spec(spec)
# Import only definitions: run module under non-main name.
spec.loader.exec_module(mod)

sample={"items":[
 {"Tdnet":{"id":"a1","pubdate":"2022-04-01 15:00","company_code":"1234","company_name":"A社","title":"自己株式の取得状況","document_url":"https://example.test/a.pdf"}},
 {"Tdnet":{"id":"a2","pubdate":"2022-04-01 15:01","company_code":"5678","company_name":"B社","title":"決算短信","document_url":"https://example.test/b.pdf"}},
 {"Tdnet":{"id":"a3","pubdate":"2022-04-01 15:02","company_code":"9012","company_name":"C社","title":"自己株式の市場買付に関するお知らせ","document_url":"https://example.test/c.pdf"}},
 {"Tdnet":{"id":"a4","pubdate":"2022-04-01 15:03","company_code":"3456","company_name":"D社","title":"立会市場における取引による自己株式の買付けの開始に関するお知らせ","document_url":"https://example.test/d.pdf"}},
 {"Tdnet":{"id":"a5","pubdate":"2022-04-01 15:04","company_code":"4567","company_name":"E社","title":"自己株式（普通株式）の取得状況及び取得終了に関するお知らせ","document_url":"https://example.test/e.pdf"}},
 {"Tdnet":{"id":"a6","pubdate":"2022-04-01 15:05","company_code":"6789","company_name":"F社","title":"自己株式の市場買い付けに関するお知らせ","document_url":"https://example.test/f.pdf"}},
 {"Tdnet":{"id":"a7","pubdate":"2022-04-01 15:06","company_code":"7890","company_name":"G社","title":"自己株式の立会外買付取引による買付けの実施に関するお知らせ","document_url":"https://example.test/g.pdf"}}
]}
old=mod.urllib.request.urlopen
class Response:
 def __enter__(self): return self
 def __exit__(self,*a): pass
 def read(self): return __import__("json").dumps(sample).encode()
def fake(*a,**k): return Response()
mod.urllib.request.urlopen=fake
rows,meta=mod.fetch_day(dt.date(2022,4,1))
mod.urllib.request.urlopen=old
assert len(rows)==7 and meta["unique_ids"]==7
assert rows[0]["id"]=="a1"
assert any(k.lower() in rows[0]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert not any(k.lower() in rows[1]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert any(k.lower() in rows[2]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert any(k.lower() in rows[3]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert any(k.lower() in rows[4]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert any(k.lower() in rows[5]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert any(k.lower() in rows[6]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
for bad in [{"items":{}},{"items":[{}]},{"items":[{"Tdnet":None}]}]:
 try:
  old=mod.urllib.request.urlopen
  mod.urllib.request.urlopen=lambda *a,**k: type("R",(),{"__enter__":lambda s:s,"__exit__":lambda *a:None,"read":lambda s:__import__("json").dumps(bad).encode()})()
  mod.fetch_day(dt.date(2022,4,1))
  raise AssertionError("invalid API schema should fail closed")
 except RuntimeError: pass
 finally: mod.urllib.request.urlopen=old
print("PASS: API schema, unique IDs, metadata extraction and fail-closed behavior")
