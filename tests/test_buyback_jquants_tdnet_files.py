import csv
# Regression scope: official J-Quants /td/files path only; no real API credentials or PDFs used.\nimport csv
import hashlib
import importlib.util
import json
import tempfile
from datetime import date
from pathlib import Path
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location(
    "jquants_tdnet_files", "scripts/download_buyback_jquants_tdnet_files.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PDF = b"%PDF-1.4\nfixture pdf bytes\n"

def write_candidates(path, rows):
    fields = [
        "official_disc_no", "third_party_id", "company_code", "company_name",
        "disc_date", "official_disc_time", "third_party_time", "official_time_source",
        "title", "disc_status", "rev_no", "is_buyback_title", "match_rule"
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

rows = [
    {"official_disc_no":"20260401123456","third_party_id":"legacy-1","company_code":"12340",
     "company_name":"A社","disc_date":"2026-04-01","official_disc_time":"10:00",
     "third_party_time":"10:00","official_time_source":"DiscTime",
     "title":"自己株式の取得状況に関するお知らせ","disc_status":"new","rev_no":"0",
     "is_buyback_title":"True","match_rule":"UNIQUE_EXACT_CODE_DATE_TITLE"},
    {"official_disc_no":"20260401123457","third_party_id":"legacy-2","company_code":"23450",
     "company_name":"B社","disc_date":"2026-04-01","official_disc_time":"10:10",
     "third_party_time":"10:10","official_time_source":"DiscTime",
     "title":"自己株式の取得状況に関するお知らせ","disc_status":"delete","rev_no":"1",
     "is_buyback_title":"True","match_rule":"UNIQUE_EXACT_CODE_DATE_TITLE"},
    {"official_disc_no":"20260401123458","third_party_id":"legacy-3","company_code":"34560",
     "company_name":"C社","disc_date":"2026-04-01","official_disc_time":"10:20",
     "third_party_time":"10:20","official_time_source":"DiscTime",
     "title":"自己株式の取得状況に関するお知らせ","disc_status":"new","rev_no":"0",
     "is_buyback_title":"True","match_rule":"UNIQUE_EXACT_CODE_DATE_TITLE"},
    {"official_disc_no":"20260401123459","third_party_id":"legacy-4","company_code":"45670",
     "company_name":"D社","disc_date":"2026-04-01","official_disc_time":"10:30",
     "third_party_time":"10:30","official_time_source":"DiscTime",
     "title":"決算短信","disc_status":"new","rev_no":"0",
     "is_buyback_title":"False","match_rule":"UNIQUE_EXACT_CODE_DATE_TITLE"},
]

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    source = root / "official_exact_buyback_matches.csv"
    write_candidates(source, rows)
    output = root / "batch"
    api_calls = []
    def fake_api(disc_no, api_key, timeout):
        assert api_key == "fixture-secret"
        api_calls.append(disc_no)
        if disc_no == "20260401123458":
            return None, 200  # files=null is not automatically a deletion
        return {"url":"https://files.jquants.example/signed/a.pdf",
                "host":"files.jquants.example"}, 200
    def fake_download(url, timeout):
        assert url == "https://files.jquants.example/signed/a.pdf"
        return PDF, 200, "application/pdf", "files.jquants.example"

    try:
        mod.process_batch(source, output, 0, 4, api_key="fixture-secret",
                          authorization_reference="fixture-plan")
    except PermissionError:
        pass
    else:
        raise AssertionError("authorization flag must fail closed")

    result = mod.process_batch(
        source, output, 0, 4, api_key="fixture-secret",
        authorization_confirmed=True, authorization_reference="fixture-plan",
        max_retries=2, delay_seconds=0, api_fn=fake_api,
        download_fn=fake_download, sleep_fn=lambda _: None, as_of_date=date(2026, 12, 20))
    assert result["source_method"] == "JQUANTS_V2_TD_FILES"
    assert result["schema_version"] == "1.2"
    assert result["source_retention_years"] == 5
    assert result["oldest_disclosure_date"] == "2026-04-01"
    assert result["estimated_earliest_retention_expiry_date"] == "2031-04-01"
    assert result["retention_priority"] == "NORMAL"
    urgent_retention = mod.retention_window_metadata(
        [{"disc_date":"2022-04-01"}], as_of_date=date(2026, 12, 20))
    assert urgent_retention["estimated_earliest_retention_expiry_date"] == "2027-04-01"
    assert urgent_retention["estimated_days_until_earliest_expiry_at_run"] == 102
    assert urgent_retention["retention_priority"] == "URGENT_WITHIN_180_DAYS"
    assert result["status_counts"] == {
        "downloaded":1, "OFFICIAL_DELETE_SKIP":1,
        "FILES_NULL_REVIEW_REQUIRED":1, "NOT_BUYBACK_TITLE_SKIP":1
    }
    assert api_calls == ["20260401123456","20260401123458","20260401123458"]
    assert (output/"pdf"/"20260401123456.pdf").read_bytes() == PDF
    manifest_text = (output/"batch_manifest.json").read_text(encoding="utf-8")
    assert "fixture-secret" not in manifest_text
    assert "signed/a.pdf" not in manifest_text

    # A matching prior ledger + candidate snapshot + PDF hash permits cache reuse.
    before = len(api_calls)
    resumed = mod.process_batch(
        source, output, 0, 4, api_key="fixture-secret",
        authorization_confirmed=True, authorization_reference="fixture-plan",
        max_retries=1, delay_seconds=0, api_fn=fake_api,
        download_fn=fake_download, sleep_fn=lambda _: None)
    assert resumed["status_counts"]["cached"] == 1
    assert len(api_calls) == before + 1  # only the unresolved files=null row is retried

    # A changed candidate snapshot must not reuse a matching DiscNo/PDF filename.
    changed = root / "changed.csv"
    changed_rows = [dict(x) for x in rows]
    changed_rows[0]["title"] = "訂正後タイトル"
    write_candidates(changed, changed_rows)
    try:
        mod.process_batch(changed, output, 0, 4, api_key="fixture-secret",
                          authorization_confirmed=True, authorization_reference="fixture-plan",
                          api_fn=fake_api, download_fn=fake_download)
    except ValueError as exc:
        assert "candidate CSV SHA-256 mismatch" in str(exc)
    else:
        raise AssertionError("changed official crosswalk must fail closed")

    # Tampering with a cached PDF forces a fresh /td/files URL and re-download.
    cached_pdf = output/"pdf"/"20260401123456.pdf"
    cached_pdf.write_bytes(b"%PDF-1.4\ntampered\n")
    before = len(api_calls)
    repaired = mod.process_batch(
        source, output, 0, 1, api_key="fixture-secret",
        authorization_confirmed=True, authorization_reference="fixture-plan",
        max_retries=1, delay_seconds=0, api_fn=fake_api,
        download_fn=fake_download, sleep_fn=lambda _: None)
    assert repaired["status_counts"] == {"downloaded":1}
    assert len(api_calls) == before + 1
    with (output/"results.csv").open(encoding="utf-8-sig", newline="") as f:
        repaired_row = next(csv.DictReader(f))
    assert mod.sha256_file(cached_pdf) == repaired_row["pdf_sha256"]

    # Tampering with results.csv invalidates the manifest-bound resume ledger.
    tampered = root/"tampered"
    import shutil
    shutil.copytree(output, tampered)
    ledger = tampered/"results.csv"
    ledger.write_text(ledger.read_text(encoding="utf-8-sig")+"\n", encoding="utf-8-sig")
    try:
        mod.process_batch(source, tampered, 0, 1, api_key="fixture-secret",
                          authorization_confirmed=True, authorization_reference="fixture-plan",
                          api_fn=fake_api, download_fn=fake_download)
    except ValueError as exc:
        assert "resume ledger SHA-256 mismatch" in str(exc)
    else:
        raise AssertionError("tampered ledger must fail closed")

# Official DiscDate must agree with the date encoded in DiscNo.
with tempfile.TemporaryDirectory() as bad_td:
    bad_date = Path(bad_td) / "bad-disc-date.csv"
    bad_rows = [dict(x) for x in rows]
    bad_rows[0]["disc_date"] = "2026-04-02"
    write_candidates(bad_date, bad_rows)
    try:
        mod.load_candidate_rows(bad_date)
    except ValueError as exc:
        assert "DiscDate does not match official DiscNo date" in str(exc)
    else:
        raise AssertionError("mismatched DiscDate/DiscNo must fail closed")

# URL/redirect boundary tests: only HTTPS public-looking hosts, no credentials/local IPs.
for bad in ("http://files.example/a.pdf", "https://user:pass@files.example/a.pdf",
            "https://127.0.0.1/a.pdf", "https://localhost/a.pdf"):
    try:
        mod.validate_pdf_url(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"unsafe file URL accepted: {bad}")

handler = mod.RejectRedirectHandler()
try:
    handler.redirect_request(None, None, 302, "Found", {}, "https://other.example/a.pdf")
except ValueError:
    pass
else:
    raise AssertionError("unverified redirect must fail closed")

print("PASS: official DiscNo requirement, J-Quants /td/files, delete/null distinction, PDF hash, snapshot-bound resume, tamper detection, secret redaction, five-year expiry warning and redirect rejection")
