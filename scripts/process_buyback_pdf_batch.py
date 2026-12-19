#!/usr/bin/env python3
"""Batch-extract and classify all PDFs acquired by download_buyback_candidate_pdfs.py.

Raw PDFs and text are preserved. Ambiguous, unreadable, corrected, planned-only,
and incomplete records remain in an explicit review queue; they are never
silently promoted to confirmed execution events.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import platform

import pymupdf
from classify_buyback_disclosures import classify
from extract_buyback_events import extract_event
from parse_buyback_fields import parse as parse_fields

PARSER_VERSION = "buyback-pdf-batch-parser-1.0.0"
REVIEW_STATES = {
    "REVIEW_REQUIRED", "OCR_REQUIRED", "CORRECTION_LINK_REQUIRED",
    "PDF_NOT_ACQUIRED", "PROCESSING_ERROR", "UNREADABLE",
}


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def module_hash(module):
    path = Path(module.__file__)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_pdf_text(pdf_path):
    doc = pymupdf.open(pdf_path)
    pages = [page.get_text("text") for page in doc]
    return "\n\n".join(pages), len(doc)


def default_ocr(pdf_path):
    if not shutil.which("tesseract"):
        raise RuntimeError("Tesseract is not installed; OCR fallback unavailable")
    from ocr_buyback_pdf import ocr_pdf
    return ocr_pdf(pdf_path)


def value_of(item):
    return item.get("value") if isinstance(item, dict) else None


def safe_id(value):
    result = re.sub(r"[^A-Za-z0-9_-]", "_", str(value or ""))
    if not result:
        raise ValueError("missing or invalid disclosure ID")
    return result


def resolve_pdf_path(batch_dir, raw_path):
    candidate = Path(str(raw_path or ""))
    if not str(raw_path or "").strip() or candidate.is_absolute():
        raise ValueError("PDF path must be a non-empty relative path")
    root = Path(batch_dir).resolve()
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("PDF path escapes the batch directory") from exc
    return resolved


def admission_state(extracted, classified, text):
    event_type = extracted.get("event_type", "")
    execution = extracted.get("execution_status", "")
    if event_type in {"preferred_share_redemption", "shareholder_application_not_issuer_buyback"}:
        return "EXCLUDED"
    if event_type in {"correction_disclosure", "change_disclosure"}:
        return "CORRECTION_LINK_REQUIRED"
    if execution == "ocr_required" or not text.strip():
        return "OCR_REQUIRED"
    if execution == "planned_only":
        return "PLAN_ONLY" if not extracted.get("review_required") else "REVIEW_REQUIRED"
    if execution == "actual_result_reported":
        if (not extracted.get("review_required")
                and value_of(extracted.get("actual_shares")) is not None
                and value_of(extracted.get("actual_amount_yen")) is not None
                and classified.get("actual_execution_evidence") == "actual_result_reported"):
            return "ACTUAL_CANDIDATE"
        return "REVIEW_REQUIRED"
    return "REVIEW_REQUIRED"


def process_batch(batch_dir, ocr_fn=None):
    batch_dir = Path(batch_dir)
    results_path = batch_dir / "results.csv"
    if not results_path.is_file():
        raise FileNotFoundError(f"missing downloader result ledger: {results_path}")
    with results_path.open(encoding="utf-8-sig", newline="") as f:
        download_rows = list(csv.DictReader(f))
    doc_ids = [str(row.get("disclosure_id", "")).strip() for row in download_rows]
    if any(not value for value in doc_ids) or len(doc_ids) != len(set(doc_ids)):
        raise ValueError("download result disclosure IDs must be non-empty and unique")
    safe_names = [safe_id(value) for value in doc_ids]
    safe_to_original = {}
    collisions = set()
    for original, safe in zip(doc_ids, safe_names):
        previous = safe_to_original.get(safe)
        if previous is not None and previous != original:
            collisions.add(safe)
        else:
            safe_to_original[safe] = original
    if collisions:
        raise ValueError(
            "disclosure IDs collide after text filename sanitization: "
            + ", ".join(sorted(collisions))
        )
    text_dir = batch_dir / "text"
    text_dir.mkdir(parents=True, exist_ok=True)

    parsed_rows, review_rows, failed_rows = [], [], []
    processing_counts = Counter()
    admission_counts = Counter()
    for row in download_rows:
        doc_id = str(row.get("disclosure_id", "")).strip()
        base = {
            "candidate_index": row.get("candidate_index", ""),
            "disclosure_id": doc_id,
            "publication_datetime": row.get("publication_datetime", ""),
            "company_code": row.get("company_code", ""),
            "company_name": row.get("company_name", ""),
            "title": row.get("title", ""),
            "document_url": row.get("document_url", ""),
            "download_status": row.get("status", ""),
            "pdf_path": row.get("pdf_path", ""),
            "pdf_sha256_expected": row.get("pdf_sha256", ""),
            "parser_version": PARSER_VERSION,
        }
        if row.get("status") not in {"downloaded", "cached"}:
            result = {**base, "processing_status": "not_downloaded",
                      "event_admission_state": "PDF_NOT_ACQUIRED",
                      "review_reason": row.get("error", row.get("status", "download unavailable"))}
            parsed_rows.append(result)
            review_rows.append(result)
            failed_rows.append(result)
            processing_counts["not_downloaded"] += 1
            admission_counts["PDF_NOT_ACQUIRED"] += 1
            continue

        pdf_path = batch_dir / str(row.get("pdf_path", ""))
        try:
            pdf_path = resolve_pdf_path(batch_dir, row.get("pdf_path", ""))
            if not pdf_path.is_file():
                raise FileNotFoundError(f"PDF path missing: {pdf_path}")
            actual_hash = sha256_file(pdf_path)
            if actual_hash != row.get("pdf_sha256"):
                raise ValueError("PDF SHA-256 does not match downloader ledger")
            text, pages = extract_pdf_text(pdf_path)
            ocr_meta = {}
            processing_status = "text_extracted"
            if not text.strip():
                try:
                    ocr_result = (ocr_fn or default_ocr)(pdf_path)
                    text = ocr_result.get("text", "")
                    ocr_meta = {k: ocr_result.get(k) for k in ("engine", "tesseract_version", "languages", "dpi", "psm")}
                    processing_status = "ocr_extracted" if text.strip() else "unreadable"
                except Exception as exc:
                    processing_status = "ocr_unavailable"
                    ocr_meta = {"error": f"{type(exc).__name__}: {exc}"}
            if text.strip():
                text_path = text_dir / f"{safe_id(doc_id)}.txt"
                text_path.write_text(text, encoding="utf-8")
                text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
                classified = classify(row.get("title", ""), text)
                extracted = extract_event(row.get("title", ""), text)
                fields = parse_fields(text)
                state = admission_state(extracted, classified, text)
                reason = classified.get("reason", "")
            else:
                text_path = None
                text_hash = ""
                classified = {"event_type": "image_or_unreadable_pdf",
                              "actual_execution_evidence": "not_assessable",
                              "reason": "テキスト抽出・OCRのいずれも利用できない"}
                extracted = {"event_type": "unreadable_pdf", "execution_status": "ocr_required",
                             "review_required": True}
                fields = {}
                state = "OCR_REQUIRED"
                reason = classified["reason"]

            result = {
                **base,
                "processing_status": processing_status,
                "event_admission_state": state,
                "pdf_sha256_actual": actual_hash,
                "pdf_bytes": pdf_path.stat().st_size,
                "pdf_pages": pages,
                "text_path": str(text_path.relative_to(batch_dir)) if text_path else "",
                "text_chars": len(text),
                "text_sha256": text_hash,
                "classification_event_type": classified.get("event_type", ""),
                "classification_execution_evidence": classified.get("actual_execution_evidence", ""),
                "classification_reason": reason,
                "extracted_event_type": extracted.get("event_type", ""),
                "execution_status": extracted.get("execution_status", ""),
                "actual_shares": value_of(extracted.get("actual_shares")),
                "actual_amount_yen": value_of(extracted.get("actual_amount_yen")),
                "planned_shares": value_of(extracted.get("planned_shares")),
                "planned_amount_yen": value_of(extracted.get("planned_amount_yen")),
                "total_shares": value_of(extracted.get("total_shares")),
                "total_amount_yen": value_of(extracted.get("total_amount_yen")),
                "cumulative_shares": value_of(extracted.get("cumulative_shares")),
                "cumulative_amount_yen": value_of(extracted.get("cumulative_amount_yen")),
                "period_shares_parsed": value_of(fields.get("period_shares")),
                "period_amount_parsed_yen": value_of(fields.get("period_amount")),
                "cumulative_shares_parsed": value_of(fields.get("cumulative_shares")),
                "cumulative_amount_parsed_yen": value_of(fields.get("cumulative_amount")),
                "resolution_limit_shares_parsed": value_of(fields.get("resolution_limit_shares")),
                "resolution_limit_amount_parsed_yen": value_of(fields.get("resolution_limit_amount")),
                "review_required": extracted.get("review_required", True),
                "review_reason": reason if state in REVIEW_STATES else "",
                "ocr_metadata_json": json.dumps(ocr_meta, ensure_ascii=False),
                "classification_json": json.dumps(classified, ensure_ascii=False),
                "extraction_json": json.dumps(extracted, ensure_ascii=False),
                "parsed_fields_json": json.dumps(fields, ensure_ascii=False),
            }
        except Exception as exc:
            result = {
                **base, "processing_status": "processing_error",
                "event_admission_state": "PROCESSING_ERROR",
                "review_reason": f"{type(exc).__name__}: {exc}",
            }
            failed_rows.append(result)
        parsed_rows.append(result)
        processing_counts[result["processing_status"]] += 1
        admission_counts[result["event_admission_state"]] += 1
        if result["event_admission_state"] in REVIEW_STATES:
            review_rows.append(result)

    def write_csv(path, rows):
        if not rows:
            Path(path).write_text("", encoding="utf-8")
            return
        with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            writer.writeheader()
            writer.writerows(rows)

    write_csv(batch_dir / "parsed_events.csv", parsed_rows)
    write_csv(batch_dir / "review_queue.csv", review_rows)
    write_csv(batch_dir / "processing_failures.csv", failed_rows)
    with (batch_dir / "parsed_events.jsonl").open("w", encoding="utf-8") as f:
        for row in parsed_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    summary = {
        "schema_version": "1.0",
        "parser_version": PARSER_VERSION,
        "runtime_versions": {
            "python": platform.python_version(),
            "pymupdf": getattr(pymupdf, "VersionBind", "unknown"),
        },
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "download_result_rows": len(download_rows),
        "processed_rows": len(parsed_rows),
        "processing_status_counts": dict(processing_counts),
        "event_admission_state_counts": dict(admission_counts),
        "review_queue_rows": len(review_rows),
        "processing_failure_rows": len(failed_rows),
        "module_sha256": {
            "classifier": module_hash(__import__("classify_buyback_disclosures")),
            "event_extractor": module_hash(__import__("extract_buyback_events")),
            "field_parser": module_hash(__import__("parse_buyback_fields")),
            "ocr_engine": module_hash(__import__("ocr_buyback_pdf")),
        },
        "policy": "Only extracted actual-result values with matching classifier evidence and no review flag are ACTUAL_CANDIDATE. All other uncertain records remain segregated.",
    }
    (batch_dir / "processing_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-dir", required=True)
    args = ap.parse_args()
    summary = process_batch(args.batch_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 2 if summary["processing_failure_rows"] else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
