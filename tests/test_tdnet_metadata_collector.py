import datetime as dt, importlib.util, pathlib, tempfile, os, sys
spec=importlib.util.spec_from_file_location("collector","scripts/collect_tdnet_buybacks.py")
mod=importlib.util.module_from_spec(spec)
# Import only definitions: run module under non-main name.
spec.loader.exec_module(mod)

sample={"items":[
 {"Tdnet":{"id":"a1","pubdate":"2022-04-01 15:00","company_code":"1234","company_name":"A社","title":"自己株式の取得状況","document_url":"https://example.test/a.pdf"}},
 {"Tdnet":{"id":"a2","pubdate":"2022-04-01 15:01","company_code":"5678","company_name":"B社","title":"決算短信","document_url":"https://example.test/b.pdf"}}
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
assert len(rows)==2 and meta["unique_ids"]==2
assert rows[0]["id"]=="a1"
assert any(k.lower() in rows[0]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
assert not any(k.lower() in rows[1]["title"].lower() for k in mod.BUYBACK_KEYWORDS)
for bad in [{"items":{}},{"items":[{}]},{"items":[{"Tdnet":None}]}]:
 try:
  old=mod.urllib.request.urlopen
  mod.urllib.request.urlopen=lambda *a,**k: type("R",(),{"__enter__":lambda s:s,"__exit__":lambda *a:None,"read":lambda s:__import__("json").dumps(bad).encode()})()
  mod.fetch_day(dt.date(2022,4,1))
  raise AssertionError("invalid API schema should fail closed")
 except RuntimeError: pass
 finally: mod.urllib.request.urlopen=old
print("PASS: API schema, unique IDs, metadata extraction and fail-closed behavior")
