import csv
import importlib.util
import tempfile
from pathlib import Path
from urllib.error import URLError

spec = importlib.util.spec_from_file_location(
    "pdf_downloader", "scripts/download_buyback_candidate_pdfs.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PDF = b"%PDF-1.4\nminimal test fixture\n"

def fake_download(url, timeout):
    if "rd.php?" in url:
        raise URLError("redirect wrapper unavailable in fixture")
    if "fail.pdf" in url:
        raise URLError("simulated transient failure")
    return PDF, url, 200, "application/pdf"

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    source = root / "candidates.csv"
    fields = ["id", "publication_datetime", "company_code",
              "company_name", "title", "document_url"]
    rows = [
        ["1001", "2026-01-01 10:00:00", "12340", "A社", "自己株式の取得状況",
         "https://webapi.yanoshin.jp/rd.php?https://www.release.tdnet.info/inbs/a.pdf"],
        ["1002", "2026-01-02 10:00:00", "23450", "B社", "自己株取得に係る事項",
         "https://www.release.tdnet.info/inbs/b.pdf"],
        ["1003", "2026-01-03 10:00:00", "34560", "C社", "自己株式の取得",
         "https://evil.example/fail.pdf"],
        ["1004", "2026-01-04 10:00:00", "45670", "D社", "自己株式の取得",
         "https://www.release.tdnet.info/inbs/fail.pdf"],
    ]
    with source.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)

    urls = mod.candidate_pdf_urls(rows[0][5])
    assert urls == [
        rows[0][5],
        "https://www.release.tdnet.info/inbs/a.pdf"
    ]

    out = root / "batch"
    try:
        mod.process_batch(source, out, 0, 1, delay_seconds=0)
    except PermissionError:
        pass
    else:
        raise AssertionError("bulk download must fail closed without authorization")

    result = mod.process_batch(
        source, out, 0, 4, delay_seconds=0, max_retries=2,
        timeout=3, download_fn=fake_download, sleep_fn=lambda _: None,
        authorization_confirmed=True, authorization_reference="fixture-only")
    assert result["processed_rows"] == 4
    assert result["status_counts"] == {
        "downloaded": 2, "invalid_url": 1, "failed": 1
    }
    assert result["failed_or_invalid"] == 2
    assert (out / "pdf" / "1001.pdf").read_bytes() == PDF
    assert (out / "pdf" / "1002.pdf").read_bytes() == PDF
    assert result["candidate_csv_sha256"]

    # Existing valid PDFs are reused without a network call.
    cached = mod.process_batch(
        source, out, 0, 1, delay_seconds=0, max_retries=1,
        timeout=3,
        download_fn=lambda *_: (_ for _ in ()).throw(AssertionError("unexpected download")),
        sleep_fn=lambda _: None, authorization_confirmed=True,
        authorization_reference="fixture-only")
    assert cached["status_counts"] == {"cached": 1}

    try:
        mod.process_batch(source, out, 0, 5, delay_seconds=0, authorization_confirmed=True, authorization_reference="fixture-only")
    except ValueError as exc:
        assert "invalid half-open range" in str(exc)
    else:
        raise AssertionError("out-of-range batch must fail closed")

print("PASS: URL allowlist, redirect fallback, PDF magic, SHA-256, failures, cache reuse, range validation")
