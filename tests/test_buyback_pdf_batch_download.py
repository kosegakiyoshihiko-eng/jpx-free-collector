import csv
import importlib.util
import shutil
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

    # A stopped batch can resume deterministically: valid PDFs are cached,
    # and only the unprocessed suffix is attempted on the second invocation.
    resume_out = root / "resume"
    calls = []
    def counted_download(url, timeout):
        calls.append(url)
        return fake_download(url, timeout)
    first = mod.process_batch(
        source, resume_out, 0, 2, delay_seconds=0, max_retries=1,
        download_fn=counted_download, sleep_fn=lambda _: None,
        authorization_confirmed=True, authorization_reference="fixture-only")
    assert first["status_counts"] == {"downloaded": 2}
    first_call_count = len(calls)
    resumed = mod.process_batch(
        source, resume_out, 0, 4, delay_seconds=0, max_retries=1,
        download_fn=counted_download, sleep_fn=lambda _: None,
        authorization_confirmed=True, authorization_reference="fixture-only")
    assert resumed["status_counts"] == {
        "cached": 2, "invalid_url": 1, "failed": 1
    }
    assert len(calls) == first_call_count + 1  # only the failed PDF URL is attempted

    # Cache reuse must be bound to the exact candidate snapshot and prior
    # result ledger, not merely to a matching disclosure ID and PDF magic.
    changed_source = root / "candidates-changed.csv"
    changed_rows = [list(row) for row in rows]
    changed_rows[0][5] = "https://www.release.tdnet.info/inbs/revised-a.pdf"
    with changed_source.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        w.writerows(changed_rows)
    try:
        mod.process_batch(
            changed_source, resume_out, 0, 2, delay_seconds=0, max_retries=1,
            download_fn=counted_download, sleep_fn=lambda _: None,
            authorization_confirmed=True, authorization_reference="fixture-only")
    except ValueError as exc:
        assert "candidate CSV SHA-256 mismatch" in str(exc)
    else:
        raise AssertionError("changed candidate snapshot must not reuse prior PDFs")
    assert len(calls) == first_call_count + 1

    # If a cached file was modified after its ledger was written, its
    # prior SHA-256/byte count must fail validation and force a new download.
    cached_pdf = resume_out / "pdf" / "1001.pdf"
    cached_pdf.write_bytes(b"%PDF-1.4\\nmodified cached content\\n")
    before_repair = len(calls)
    repaired = mod.process_batch(
        source, resume_out, 0, 2, delay_seconds=0, max_retries=1,
        download_fn=counted_download, sleep_fn=lambda _: None,
        authorization_confirmed=True, authorization_reference="fixture-only")
    assert repaired["status_counts"] == {"downloaded": 1, "cached": 1}
    assert len(calls) == before_repair + 2  # Yanoshin wrapper fails, direct TDnet URL succeeds
    with (resume_out/"results.csv").open(encoding="utf-8-sig", newline="") as f:
        repaired_rows = list(csv.DictReader(f))
    repaired_row = next(row for row in repaired_rows if row["disclosure_id"] == "1001")
    assert mod.valid_existing_pdf(cached_pdf)["sha256"] == repaired_row["pdf_sha256"]

    # The result ledger itself is hashed in the manifest; accidental edits
    # must invalidate resume before any cache is reused.
    tampered_resume = root / "tampered-resume"
    shutil.copytree(resume_out, tampered_resume)
    tampered_ledger = tampered_resume / "results.csv"
    tampered_ledger.write_text(
        tampered_ledger.read_text(encoding="utf-8-sig") + "\\n",
        encoding="utf-8-sig")
    before_tamper_check = len(calls)
    try:
        mod.process_batch(
            source, tampered_resume, 0, 2, delay_seconds=0, max_retries=1,
            download_fn=counted_download, sleep_fn=lambda _: None,
            authorization_confirmed=True, authorization_reference="fixture-only")
    except ValueError as exc:
        assert "result ledger SHA-256 mismatch" in str(exc)
    else:
        raise AssertionError("tampered resume ledger must fail closed")
    assert len(calls) == before_tamper_check

    # Duplicate raw IDs and distinct IDs that collapse to one sanitized
    # filename must fail before creating the output directory.
    def write_candidates(path, ids):
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(fields)
            for idx, doc_id in enumerate(ids):
                w.writerow([doc_id, "2026-01-01 10:00:00", "12340",
                            "A社", "自己株式の取得",
                            "https://www.release.tdnet.info/inbs/a.pdf"])
    duplicate_csv = root / "duplicate.csv"
    write_candidates(duplicate_csv, ["same", "same"])
    duplicate_out = root / "duplicate-out"
    try:
        mod.process_batch(duplicate_csv, duplicate_out, 0, 2,
                          authorization_confirmed=True,
                          authorization_reference="fixture-only")
    except ValueError as exc:
        assert "globally unique" in str(exc)
    else:
        raise AssertionError("duplicate candidate IDs must fail closed")
    assert not duplicate_out.exists()

    collision_csv = root / "collision.csv"
    write_candidates(collision_csv, ["A/B", "A_B"])
    collision_out = root / "collision-out"
    try:
        mod.process_batch(collision_csv, collision_out, 0, 2,
                          authorization_confirmed=True,
                          authorization_reference="fixture-only")
    except ValueError as exc:
        assert "collide after filename sanitization" in str(exc)
    else:
        raise AssertionError("sanitized filename collision must fail closed")
    assert not collision_out.exists()

print("PASS: URL allowlist, redirect fallback, PDF magic, SHA-256, failures, cache reuse, partial resume, duplicate ID and sanitized filename collision guards, range validation")
