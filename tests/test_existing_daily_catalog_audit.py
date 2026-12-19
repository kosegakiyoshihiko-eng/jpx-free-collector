import importlib.util
import sqlite3
import tempfile
from pathlib import Path

spec=importlib.util.spec_from_file_location("audit","scripts/audit_existing_daily_catalog.py")
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as td:
    root=Path(td); source=root/"catalog.sqlite3"; out=root/"audit"
    con=sqlite3.connect(source)
    con.execute("CREATE TABLE daily_bars(code TEXT, date TEXT, close REAL, volume INTEGER)")
    con.executemany("INSERT INTO daily_bars VALUES(?,?,?,?)",[
        ("72030","2026-01-05",3200.0,1000),
        ("72030","2026-01-06",3250.0,1200),
        ("58030","2026-01-05",8000.0,500),
    ])
    con.execute("CREATE TABLE instrument_master(code TEXT PRIMARY KEY, symbol TEXT)")
    con.executemany("INSERT INTO instrument_master VALUES(?,?)",[("72030","7203"),("58030","5803")])
    con.commit(); con.close()
    result=mod.run(source,out)
    assert result["integrity"]=="ok"
    assert result["tables"]==2
    assert result["total_rows"]==5
    import json
    report=json.loads(Path(result["report"]).read_text(encoding="utf-8"))
    assert report["source_changed_during_backup"] is False
    assert report["sidecars_changed_during_backup"] is False
    assert report["source_state_changed_during_backup"] is False
    inv={x["table"]:x for x in report["table_inventory"]}
    assert inv["daily_bars"]["rows"]==3
    assert inv["daily_bars"]["date_ranges"]["date"]=={"min":"2026-01-05","max":"2026-01-06"}
    assert inv["daily_bars"]["distinct_code_counts"]["code"]==2
    assert source.exists() and source.stat().st_size>0
print("PASS: read-only source, consistent SQLite backup, integrity, schema, row counts, date range, distinct symbols")
