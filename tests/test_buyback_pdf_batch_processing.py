import csv
import hashlib
import importlib.util
import sys
import tempfile
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path("scripts").resolve()))
spec = importlib.util.spec_from_file_location(
    "pdf_batch_processor", "scripts/process_buyback_pdf_batch.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def make_pdf(path, text):
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        # PyMuPDF's default Helvetica font cannot encode Japanese glyphs; use
        # its built-in Japanese CJK font so extraction tests the parser, not tofu.
        page.insert_text((72, 72), text, fontname="japan", fontsize=11)
    doc.save(path)
    doc.close()

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    batch = root / "batch"
    pdf_dir = batch / "pdf"
    pdf_dir.mkdir(parents=True)

    actual_text = (
        "自己株式の取得状況\n"
        "取得の内容\n"
        "取得した株式の総数 1,000 株\n"
        "株式の取得価額の総額 2,000,000 円\n"
        "以上"
    )
    planned_text = (
        "自己株式の買付けの内容\n"
        "取得し得る株式の総数 100,000 株\n"
        "株式の取得価額の総額 100,000,000 円\n"
        "（ご参考）"
    )
    make_pdf(pdf_dir / "1.pdf", actual_text)
    make_pdf(pdf_dir / "2.pdf", planned_text)
    make_pdf(pdf_dir / "3.pdf", "")  # OCR-only page

    # Guard against a silently invalid Japanese fixture (e.g. Helvetica tofu).
    extracted_fixture_text, _ = mod.extract_pdf_text(pdf_dir / "1.pdf")
    assert "自己株式" in extracted_fixture_text

    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    fields = [
        "candidate_index","disclosure_id","publication_datetime","company_code",
        "company_name","title","document_url","status","attempts","http_status",
        "content_type","final_url","pdf_path","pdf_bytes","pdf_sha256","error"
    ]
    rows = [
        {"candidate_index":"0","disclosure_id":"1001","publication_datetime":"2026-01-01 10:00:00",
         "company_code":"12340","company_name":"A社","title":"自己株式の取得状況に関するお知らせ",
         "document_url":"https://www.release.tdnet.info/inbs/1.pdf","status":"downloaded",
         "pdf_path":"pdf/1.pdf","pdf_sha256":digest(pdf_dir/"1.pdf")},
        {"candidate_index":"1","disclosure_id":"1002","publication_datetime":"2026-01-02 10:00:00",
         "company_code":"23450","company_name":"B社","title":"自己株式の市場買付開始に関するお知らせ",
         "document_url":"https://www.release.tdnet.info/inbs/2.pdf","status":"downloaded",
         "pdf_path":"pdf/2.pdf","pdf_sha256":digest(pdf_dir/"2.pdf")},
        {"candidate_index":"2","disclosure_id":"1003","publication_datetime":"2026-01-03 10:00:00",
         "company_code":"34560","company_name":"C社","title":"自己株式の取得状況に関するお知らせ",
         "document_url":"https://www.release.tdnet.info/inbs/3.pdf","status":"downloaded",
         "pdf_path":"pdf/3.pdf","pdf_sha256":digest(pdf_dir/"3.pdf")},
        {"candidate_index":"3","disclosure_id":"1004","publication_datetime":"2026-01-04 10:00:00",
         "company_code":"45670","company_name":"D社","title":"自己株式の取得状況に関するお知らせ",
         "document_url":"https://www.release.tdnet.info/inbs/4.pdf","status":"failed",
         "pdf_path":"","pdf_sha256":"","error":"simulated 404"},
    ]
    with (batch/"results.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

    def fake_ocr(_path):
        return {"text": actual_text, "engine":"fixture", "tesseract_version":"fixture-5.3.0",
                "languages":"jpn", "dpi":300, "psm":[6,11]}

    summary = mod.process_batch(batch, ocr_fn=fake_ocr)
    assert summary["download_result_rows"] == 4
    assert summary["event_admission_state_counts"]["ACTUAL_CANDIDATE"] == 2
    assert summary["event_admission_state_counts"]["PLAN_ONLY"] == 1
    assert summary["event_admission_state_counts"]["PDF_NOT_ACQUIRED"] == 1
    assert summary["review_queue_rows"] == 1
    assert summary["processing_failure_rows"] == 1

    with (batch/"parsed_events.csv").open(encoding="utf-8-sig",newline="") as f:
        parsed=list(csv.DictReader(f))
    by_id={x["disclosure_id"]:x for x in parsed}
    assert by_id["1001"]["actual_shares"] == "1000.0"
    assert by_id["1001"]["actual_amount_yen"] == "2000000.0"
    assert by_id["1002"]["planned_shares"] == "100000.0"
    assert by_id["1002"]["event_admission_state"] == "PLAN_ONLY"
    assert by_id["1003"]["processing_status"] == "ocr_extracted"
    assert by_id["1003"]["event_admission_state"] == "ACTUAL_CANDIDATE"
    import json
    ocr_meta = json.loads(by_id["1003"]["ocr_metadata_json"])
    assert ocr_meta["tesseract_version"] == "fixture-5.3.0"
    processing_summary = json.loads((batch/"processing_summary.json").read_text(encoding="utf-8"))
    assert processing_summary["runtime_versions"]["python"]
    assert processing_summary["runtime_versions"]["pymupdf"]
    assert processing_summary["module_sha256"]["ocr_engine"]
    assert by_id["1004"]["event_admission_state"] == "PDF_NOT_ACQUIRED"

    # Duplicate result IDs and IDs that collapse to the same text filename
    # must fail before the processor creates/overwrites text outputs.
    def write_result_ledger(folder, ledger_rows):
        folder.mkdir(parents=True, exist_ok=True)
        with (folder/"results.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(ledger_rows)

    duplicate_batch = root / "duplicate-results"
    duplicate_rows = [dict(rows[0]), dict(rows[0])]
    write_result_ledger(duplicate_batch, duplicate_rows)
    try:
        mod.process_batch(duplicate_batch)
    except ValueError as exc:
        assert "disclosure IDs must be non-empty and unique" in str(exc)
    else:
        raise AssertionError("duplicate result rows must fail closed")
    assert not (duplicate_batch/"text").exists()

    collision_batch = root / "collision-results"
    collision_rows = [dict(rows[0]), dict(rows[1])]
    collision_rows[0]["disclosure_id"] = "A/B"
    collision_rows[1]["disclosure_id"] = "A_B"
    write_result_ledger(collision_batch, collision_rows)
    try:
        mod.process_batch(collision_batch)
    except ValueError as exc:
        assert "collide after text filename sanitization" in str(exc)
    else:
        raise AssertionError("sanitized text filename collision must fail closed")
    assert not (collision_batch/"text").exists()

    # A crafted results.csv must not let the processor read a PDF outside
    # its batch root through ../ traversal or a symlink-resolved path.
    traversal_batch = root / "traversal"
    outside_pdf = root / "outside.pdf"
    outside_pdf.write_bytes((pdf_dir/"1.pdf").read_bytes())
    traversal_row = dict(rows[0])
    traversal_row["pdf_path"] = "../outside.pdf"
    traversal_row["pdf_sha256"] = digest(outside_pdf)
    write_result_ledger(traversal_batch, [traversal_row])
    traversal_summary = mod.process_batch(traversal_batch)
    assert traversal_summary["processing_failure_rows"] == 1
    with (traversal_batch/"parsed_events.csv").open(encoding="utf-8-sig", newline="") as f:
        traversal_result = next(csv.DictReader(f))
    assert traversal_result["processing_status"] == "processing_error"
    assert "escapes the batch directory" in traversal_result["review_reason"]

print("PASS: text extraction, OCR fallback, provenance, planned/actual separation, SHA-256, duplicate/collision/path-traversal guards")
