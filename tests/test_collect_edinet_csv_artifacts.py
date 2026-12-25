import importlib.util,tempfile,sqlite3
from pathlib import Path
s=importlib.util.spec_from_file_location("c","scripts/collect_edinet_buyback_filings.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
 c=m.init_db(Path(td)/"x.db")
 item={"docID":"D1","docTypeCode":"220","xbrlFlag":"1","csvFlag":"1","pdfFlag":"1","secCode":"12340"}
 m.upsert(c,"2026-01-01",item)
 cols={x[1] for x in c.execute("pragma table_info(filings)")}
 assert {"csv_download_status","csv_zip_path","csv_zip_sha256"}<=cols
 assert c.execute("select csv_download_status from filings where doc_id='D1'").fetchone()[0]=="pending"
 c.close()
print("PASS: migration-safe CSV artifact columns and filing metadata")
