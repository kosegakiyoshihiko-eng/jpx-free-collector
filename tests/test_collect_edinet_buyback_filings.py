import importlib.util, tempfile
from pathlib import Path
s=importlib.util.spec_from_file_location("collector","scripts/collect_edinet_buyback_filings.py")
m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
 c=m.init_db(Path(td)/"db.sqlite")
 x={"docID":"S100A","docTypeCode":"220","secCode":"12340","filerName":"TEST","xbrlFlag":"1"}
 m.upsert(c,"2026-01-01",x); m.upsert(c,"2026-01-01",x)
 assert c.execute("select count(*) from filings").fetchone()[0]==1
 y={**x,"docID":"S100B","docTypeCode":"230","parentDocID":"S100A"}
 m.upsert(c,"2026-01-02",y)
 assert c.execute("select parent_doc_id from filings where doc_id='S100B'").fetchone()[0]=="S100A"
 assert m.sha256(b"abc")=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
 c.close()
print("PASS: idempotency, original/correction types, parent linkage, SHA256")
