import datetime as dt, importlib.util, json, urllib.error
spec=importlib.util.spec_from_file_location("collector","scripts/collect_tdnet_buybacks.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

sample={"total_count":2,"items":[
 {"Tdnet":{"id":"a1","pubdate":"2022-04-01 15:00","company_code":"1234","company_name":"A社","title":"自己株式の取得状況","document_url":"https://example.test/a.pdf"}},
 {"Tdnet":{"id":"a2","pubdate":"2022-04-01 15:01","company_code":"5678","company_name":"B社","title":"決算短信","document_url":"https://example.test/b.pdf"}}
]}
class Response:
 def __enter__(self): return self
 def __exit__(self,*a): pass
 def read(self): return json.dumps(sample).encode()
old=mod.urllib.request.urlopen
calls={"n":0}
def transient(*a,**k):
 calls["n"]+=1
 if calls["n"]<3: raise urllib.error.URLError("temporary")
 return Response()
mod.urllib.request.urlopen=transient
old_sleep=mod.time.sleep;mod.time.sleep=lambda *_:None
payload=mod.request_json(dt.date(2022,4,1))
assert calls["n"]==3 and payload["total_count"]==2
rows,meta=mod.fetch_day(dt.date(2022,4,1))
assert len(rows)==2 and meta["unique_ids"]==2 and meta["total_count"]==2
assert rows[0]["id"]=="a1"
mod.urllib.request.urlopen=old;mod.time.sleep=old_sleep

def run_bad(bad):
 old=mod.urllib.request.urlopen
 class R:
  def __enter__(self): return self
  def __exit__(self,*a): pass
  def read(self): return json.dumps(bad).encode()
 mod.urllib.request.urlopen=lambda *a,**k:R()
 oldretries=mod.MAX_RETRIES;mod.MAX_RETRIES=1
 try:
  try: mod.fetch_day(dt.date(2022,4,1))
  except RuntimeError: return
  raise AssertionError("invalid API response should fail closed")
 finally:
  mod.urllib.request.urlopen=old;mod.MAX_RETRIES=oldretries

run_bad({"items":{}})
run_bad({"total_count":3,"items":[{"Tdnet":{"id":"x"}}]})
run_bad({"total_count":1,"items":[{}]})
print("PASS: transient retry, total_count integrity, schema validation, and fail-closed behavior")
