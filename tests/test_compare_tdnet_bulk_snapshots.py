import csv
import gzip
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "tdnet_diff", "scripts/compare_tdnet_bulk_snapshots.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

FIELDS = ["DiscNo","Code","Name","DiscDate","DiscTime","Title","DiscStatus","RevNo","DiscItems","Docs"]

def write(path, rows):
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

def row(no, title, status="", rev="1"):
    return {"DiscNo":no,"Code":"12340","Name":"A社","DiscDate":"2026-04-01","DiscTime":"15:00",
            "Title":title,"DiscStatus":status,"RevNo":rev,"DiscItems":"11101","Docs":"g"}

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    older = root / "older.csv.gz"
    newer = root / "newer.csv.gz"
    old_rows = [row("00000000000001","自己株式の取得決議"), row("00000000000002","月次取得状況")]
    new_rows = [
        row("00000000000001","自己株式の取得決議（訂正）","revision","2"),
        row("00000000000003","取得終了"),
    ]
    write(older, old_rows)
    write(newer, new_rows)
    old_hash = hashlib.sha256(older.read_bytes()).hexdigest()
    new_hash = hashlib.sha256(newer.read_bytes()).hexdigest()

    result = mod.compare_snapshots(
        older, newer, "2026-04-02T00:00:00Z", "2026-04-03T00:00:00Z", root/"diff"
    )
    assert result["added_disc_no_count"] == 1
    assert result["same_disc_no_changed_count"] == 1
    assert result["unchanged_disc_no_count"] == 0
    assert result["not_in_newer_snapshot_count"] == 1
    assert "NOT classified as deleted" in " ".join(result["interpretation_limits"])
    diff = json.loads((root/"diff"/"tdnet_snapshot_diff_rows.json").read_text(encoding="utf-8"))
    assert diff["same_discno_changed_rows"][0]["DiscNo"] == "00000000000001"
    assert diff["same_discno_changed_rows"][0]["change_class"] == "SAME_DISCNO_REVISION_OR_INDEX_CHANGE"
    assert diff["not_in_newer_snapshot_discnos"] == ["00000000000002"]
    assert hashlib.sha256(older.read_bytes()).hexdigest() == old_hash
    assert hashlib.sha256(newer.read_bytes()).hexdigest() == new_hash

    # Duplicate DiscNo keys fail closed.
    dup = root / "duplicate.csv.gz"
    write(dup, [row("00000000000001","A"), row("00000000000001","B")])
    try:
        mod.compare_snapshots(older, dup, "2026-04-02T00:00:00Z", "2026-04-03T00:00:00Z", root/"dupout")
    except ValueError as exc:
        assert "Duplicate DiscNo" in str(exc)
    else:
        raise AssertionError("duplicate DiscNo unexpectedly passed")

    # A row absent from a newer snapshot is not silently treated as delete.
    bad_time = root / "bad_time"
    try:
        mod.compare_snapshots(older, newer, "2026-04-04T00:00:00Z", "2026-04-03T00:00:00Z", bad_time)
    except ValueError as exc:
        assert "later" in str(exc)
    else:
        raise AssertionError("non-increasing snapshot time unexpectedly passed")

print("PASS: local TDnet snapshot diff, same-DiscNo change, added ID, rolling-window absence, duplicate fail-closed and source immutability")
