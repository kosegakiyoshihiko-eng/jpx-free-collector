import datetime as dt, importlib.util, json, tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location("collector","scripts/collect_tdnet_buybacks.py")
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
with tempfile.TemporaryDirectory() as td:
 mod.OUT=Path(td)
 mod.DELAY=0
 def fake_fetch(day):
  rows=[{"id":day.strftime("%Y%m%d")+"-1","publication_datetime":day.isoformat()+" 15:00","company_code":"12340","company_name":"A社","title":"自己株式の取得状況","document_url":"https://example.test/a.pdf"}]
  meta={"date":day.isoformat(),"requested_limit":5000,"returned":1,"total_count":1,"unique_ids":1,"saturated":False}
  return rows,meta
 mod.fetch_day=fake_fetch
 result=mod.collect(dt.date(2022,4,1),dt.date(2022,4,4))
 daily=json.loads((mod.OUT/"daily_audit.json").read_text())
 progress=json.loads((mod.OUT/"collection_progress.json").read_text())
 assert result["weekdays_queried"]==2
 assert len(daily)==2 and daily[-1]["date"]=="2022-04-04"
 assert progress["completed_weekdays"]==2 and progress["records_seen"]==2
 assert progress["last_completed_date"]=="2022-04-04"
 assert result["daily_records"]==progress["records_seen"]
print("PASS: final partial batch is flushed; manifest, daily_audit, and progress agree")
