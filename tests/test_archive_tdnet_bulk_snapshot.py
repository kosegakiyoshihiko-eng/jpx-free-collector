import csv
import gzip
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "tdnet_archive", "scripts/archive_tdnet_bulk_snapshot.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    source_dir = root / "source"
    source_dir.mkdir()
    source = source_dir / "official_tdnet.csv.gz"
    archive = root / "archive"
    rows = [
        {"DiscNo":"20260401150000","Code":"12340","Name":"A社","DiscDate":"2026-04-01","DiscTime":"15:00","Title":"自己株式の取得に関するお知らせ","DiscStatus":"","RevNo":"1","DiscItems":"11101","Docs":"g"},
        {"DiscNo":"20260401150000","Code":"12340","Name":"A社","DiscDate":"2026-04-01","DiscTime":"15:00","Title":"自己株式の取得に関するお知らせ","DiscStatus":"revision","RevNo":"2","DiscItems":"11101","Docs":"g"},
        {"DiscNo":"20260402100000","Code":"56780","Name":"B社","DiscDate":"2026-04-02","DiscTime":"10:00","Title":"決算短信","DiscStatus":"delete","RevNo":"1","DiscItems":"11102","Docs":"g"},
    ]
    with gzip.open(source, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    before = hashlib.sha256(source.read_bytes()).hexdigest()

    # Rights gate must fail before creating an archive.
    try:
        mod.archive_snapshot(source, archive, "2026-04-02T00:00:00Z", "2026-04-02T01:00:00Z", "", False)
    except PermissionError:
        pass
    else:
        raise AssertionError("rights gate did not fail closed")
    assert not archive.exists()

    result = mod.archive_snapshot(
        source, archive, "2026-04-02T00:00:00Z", "2026-04-02T01:00:00+09:00",
        "SYNTHETIC-TEST-LICENSE-REF", True
    )
    assert result["status"] == "ARCHIVED_LOCAL_TDNET_BULK_SNAPSHOT"
    assert result["row_count"] == 3
    assert result["duplicate_disc_no_rows"] == 1
    manifest = json.loads(Path(result["manifest_file"]).read_text(encoding="utf-8"))
    assert manifest["sha256"] == before
    assert manifest["data_summary"]["unique_disc_no_count"] == 2
    assert manifest["data_summary"]["disc_status_counts"]["revision"] == 1
    assert manifest["data_summary"]["disc_status_counts"]["delete"] == 1
    assert "vendor availability timestamp" in " ".join(manifest["limitations"])
    assert hashlib.sha256(Path(result["archive_file"]).read_bytes()).hexdigest() == before

    repeated = mod.archive_snapshot(
        source, archive, "2026-04-02T00:00:00Z", "2026-04-02T02:00:00Z",
        "SYNTHETIC-TEST-LICENSE-REF", True
    )
    assert repeated["status"] == "ALREADY_ARCHIVED_IDENTICAL_SNAPSHOT"

    # Invalid gzip/header must fail without creating output.
    invalid = source_dir / "invalid.csv.gz"
    invalid.write_bytes(b"not a gzip file")
    try:
        mod.archive_snapshot(
            invalid, root / "invalid_archive", "2026-04-02T00:00:00Z",
            "2026-04-02T01:00:00Z", "SYNTHETIC-TEST-LICENSE-REF", True
        )
    except (OSError, EOFError):
        pass
    else:
        raise AssertionError("invalid gzip unexpectedly passed")

    assert hashlib.sha256(source.read_bytes()).hexdigest() == before

print("PASS: rights-gated local TDnet snapshot archive, hash, revision status, duplicate ID, idempotence, invalid gzip and source immutability")
