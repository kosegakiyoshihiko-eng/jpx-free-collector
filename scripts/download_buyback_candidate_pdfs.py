#!/usr/bin/env python3
"""Legacy direct-TDnet-host downloader for buyback candidate PDFs.

This route follows the third-party Yanoshin index redirect to release.tdnet.info.
It is NOT the J-Quants /td/files route. A J-Quants TDnet add-on alone must not be
assumed to authorize this direct-host workflow; explicit JPX permission or a
contract that specifically covers this retrieval method is required.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

INDEX_HOST = "webapi.yanoshin.jp"
PDF_HOSTS = {"www.release.tdnet.info", "release.tdnet.info"}
USER_AGENT = "IRCS-BUYBACK-DATA-PIPELINE/1.0"


class AllowlistedRedirectHandler(HTTPRedirectHandler):
    """Reject a redirect before urllib connects to a non-allowlisted host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != "https" or target.hostname not in PDF_HOSTS:
            raise ValueError(
                f"blocked redirect before connection: {target.scheme}://{target.hostname}"
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def candidate_pdf_urls(raw_url: str) -> list[str]:
    raw_url = (raw_url or "").strip()
    if not raw_url:
        raise ValueError("missing document_url")
    parsed = urlsplit(raw_url)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("document_url must be an HTTPS URL without credentials")
    if parsed.hostname == INDEX_HOST and parsed.path.rstrip("/").endswith("/rd.php"):
        direct = unquote(parsed.query).strip()
        dp = urlsplit(direct)
        if dp.scheme != "https" or dp.hostname not in PDF_HOSTS or dp.username or dp.password:
            raise ValueError("Yanoshin redirect does not contain an allowed original TDnet PDF URL")
        return [raw_url, direct]
    if parsed.hostname in PDF_HOSTS and parsed.path.lower().endswith(".pdf"):
        return [raw_url]
    raise ValueError(f"unsupported document host/path: {parsed.hostname}{parsed.path}")


def fetch_pdf(url: str, timeout: int = 45):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ({INDEX_HOST} | PDF_HOSTS):
        raise ValueError("blocked non-allowlisted URL")
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"})
    opener = build_opener(AllowlistedRedirectHandler())
    with opener.open(req, timeout=timeout) as response:
        final_url = response.geturl()
        final = urlsplit(final_url)
        if final.scheme != "https" or final.hostname not in PDF_HOSTS:
            raise ValueError(f"redirected to non-TDnet host: {final.hostname}")
        data = response.read()
        if b"%PDF-" not in data[:1024]:
            raise ValueError(f"response is not a PDF (content-type={response.headers.get('Content-Type', '')})")
        return data, final_url, getattr(response, "status", 200), response.headers.get("Content-Type", "")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_existing_pdf(path: Path):
    if not path.is_file():
        return None
    data = path.read_bytes()
    if b"%PDF-" not in data[:1024]:
        return None
    return {"bytes": len(data), "sha256": sha256_bytes(data)}


def load_resume_ledger(output_dir: Path, candidate_sha: str, candidate_rows: list[dict]):
    manifest_path = output_dir / "batch_manifest.json"
    ledger_path = output_dir / "results.csv"
    if not manifest_path.exists() and not ledger_path.exists():
        return {}
    if not manifest_path.is_file() or not ledger_path.is_file():
        raise ValueError("incomplete resume state: both batch_manifest.json and results.csv are required")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("candidate_csv_sha256") != candidate_sha:
        raise ValueError("resume candidate CSV SHA-256 mismatch; refusing to reuse cached PDFs")
    if manifest.get("candidate_rows_total") != len(candidate_rows):
        raise ValueError("resume candidate row count mismatch; refusing to reuse cached PDFs")
    ledger_bytes = ledger_path.read_bytes()
    if manifest.get("results_csv_sha256") != sha256_bytes(ledger_bytes):
        raise ValueError("resume result ledger SHA-256 mismatch; refusing to reuse cached PDFs")
    with ledger_path.open(encoding="utf-8-sig", newline="") as f:
        prior_rows = list(csv.DictReader(f))
    prior_by_index = {}
    for prior in prior_rows:
        try:
            index = int(prior.get("candidate_index", ""))
        except (TypeError, ValueError) as exc:
            raise ValueError("resume ledger contains invalid candidate_index") from exc
        if index in prior_by_index or not (0 <= index < len(candidate_rows)):
            raise ValueError("resume ledger contains duplicate or out-of-range candidate_index")
        source = candidate_rows[index]
        expected = {
            "disclosure_id": str(source.get("id", "")).strip(),
            "publication_datetime": str(source.get("publication_datetime", "")),
            "company_code": str(source.get("company_code", "")),
            "company_name": str(source.get("company_name", "")),
            "title": str(source.get("title", "")),
            "document_url": str(source.get("document_url", "")),
        }
        if any(str(prior.get(key, "")) != value for key, value in expected.items()):
            raise ValueError(f"resume ledger identity mismatch at candidate index {index}")
        prior_by_index[index] = prior
    return prior_by_index


def safe_id(value: str) -> str:
    result = re.sub(r"[^A-Za-z0-9_-]", "_", str(value or ""))
    if not result:
        raise ValueError("missing or invalid disclosure id")
    return result


def process_batch(candidate_csv: Path, output_dir: Path, start_index: int, end_index: int,
                  delay_seconds: float = 2.0, max_retries: int = 4, timeout: int = 45,
                  download_fn=fetch_pdf, sleep_fn=time.sleep,
                  authorization_confirmed: bool = False, authorization_reference: str = ""):
    if not authorization_confirmed or not str(authorization_reference).strip():
        raise PermissionError(
            "Legacy direct TDnet-host retrieval is blocked until written JPX permission or a TDnet API contract explicitly covering this direct-host method is confirmed and referenced. A J-Quants /td/files add-on alone does not authorize this workflow."
        )
    with candidate_csv.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("candidate CSV is empty")
    if not (0 <= start_index < end_index <= len(rows)):
        raise ValueError(f"invalid half-open range [{start_index}, {end_index}) for {len(rows)} candidates")
    ids = [str(r.get("id", "")).strip() for r in rows]
    if any(not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("candidate IDs must be non-empty and globally unique")
    safe_ids = [safe_id(value) for value in ids]
    safe_to_original = {}
    collisions = set()
    for original, safe in zip(ids, safe_ids):
        previous = safe_to_original.get(safe)
        if previous is not None and previous != original:
            collisions.add(safe)
        else:
            safe_to_original[safe] = original
    if collisions:
        raise ValueError(
            "candidate IDs collide after filename sanitization: "
            + ", ".join(sorted(collisions))
        )

    candidate_sha = hashlib.sha256(candidate_csv.read_bytes()).hexdigest()
    resume_ledger = load_resume_ledger(output_dir, candidate_sha, rows)
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir = output_dir / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    results = []
    selected = rows[start_index:end_index]

    for offset, row in enumerate(selected):
        index = start_index + offset
        doc_id = str(row["id"]).strip()
        record = {
            "candidate_index": index, "disclosure_id": doc_id,
            "publication_datetime": row.get("publication_datetime", ""),
            "company_code": row.get("company_code", ""),
            "company_name": row.get("company_name", ""),
            "title": row.get("title", ""),
            "document_url": row.get("document_url", ""),
            "status": "", "attempts": 0, "http_status": "",
            "content_type": "", "final_url": "", "pdf_path": "",
            "pdf_bytes": "", "pdf_sha256": "", "error": ""
        }
        dest = pdf_dir / (safe_id(doc_id) + ".pdf")
        prior = resume_ledger.get(index)
        if prior and prior.get("status") in {"downloaded", "cached"}:
            prior_path = Path(str(prior.get("pdf_path", "")))
            expected_relative = Path("pdf") / (safe_id(doc_id) + ".pdf")
            if prior_path != expected_relative:
                raise ValueError(f"resume ledger PDF path mismatch at candidate index {index}")
            existing = valid_existing_pdf(dest)
            if (existing and existing["sha256"] == str(prior.get("pdf_sha256", ""))
                    and existing["bytes"] == int(prior.get("pdf_bytes", 0) or 0)):
                record.update(status="cached", pdf_path=str(dest.relative_to(output_dir)),
                              pdf_bytes=existing["bytes"], pdf_sha256=existing["sha256"])
                results.append(record)
                continue

        try:
            urls = candidate_pdf_urls(record["document_url"])
        except Exception as exc:
            record.update(status="invalid_url", error=f"{type(exc).__name__}: {exc}")
            results.append(record)
            continue

        errors = []
        success = False
        for attempt in range(1, max_retries + 1):
            record["attempts"] = attempt
            for url in urls:
                try:
                    data, final_url, http_status, content_type = download_fn(url, timeout)
                    if not isinstance(data, bytes) or b"%PDF-" not in data[:1024]:
                        raise ValueError("downloaded payload failed PDF magic-byte validation")
                    temp = dest.with_suffix(".pdf.part")
                    temp.write_bytes(data)
                    temp.replace(dest)
                    record.update(status="downloaded", http_status=http_status,
                                  content_type=content_type, final_url=final_url,
                                  pdf_path=str(dest.relative_to(output_dir)),
                                  pdf_bytes=len(data), pdf_sha256=sha256_bytes(data))
                    success = True
                    break
                except (HTTPError, URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
                    errors.append(f"{url}: {type(exc).__name__}: {exc}")
                except Exception as exc:
                    errors.append(f"{url}: {type(exc).__name__}: {exc}")
            if success:
                break
            if attempt < max_retries:
                sleep_fn(min(2 ** (attempt - 1), 8))
        if not success:
            record.update(status="failed", error=" || ".join(errors)[-4000:])
        results.append(record)
        if delay_seconds > 0 and offset + 1 < len(selected):
            sleep_fn(delay_seconds)

    counts = {}
    for row in results:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    manifest = {
        "schema_version": "1.1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_csv": candidate_csv.name,
        "candidate_csv_sha256": candidate_sha,
        "candidate_rows_total": len(rows),
        "start_index_inclusive": start_index,
        "end_index_exclusive": end_index,
        "processed_rows": len(results),
        "status_counts": counts,
        "downloaded_or_cached": counts.get("downloaded", 0) + counts.get("cached", 0),
        "failed_or_invalid": counts.get("failed", 0) + counts.get("invalid_url", 0),
        "delay_seconds": delay_seconds,
        "max_retries": max_retries,
        "timeout_seconds": timeout,
        "pdf_source_policy": "original TDnet PDF hosts only; Yanoshin used only as an index/redirect",
        "authorization_confirmed": authorization_confirmed,
        "authorization_reference": authorization_reference,
        "classification_policy": "title candidate only; PDF acquisition does not establish a confirmed buyback"
    }
    with (output_dir / "results.jsonl").open("w", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    if results:
        with (output_dir / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
    ledger_path = output_dir / "results.csv"
    manifest["results_csv_sha256"] = sha256_bytes(ledger_path.read_bytes()) if ledger_path.is_file() else ""
    (output_dir / "batch_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate-csv", required=True)
    ap.add_argument("--start-index", type=int, required=True)
    ap.add_argument("--end-index", type=int, required=True, help="exclusive")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--delay-seconds", type=float, default=2.0)
    ap.add_argument("--max-retries", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=45)
    ap.add_argument("--authorization-confirmed", action="store_true")
    ap.add_argument("--authorization-reference", required=True)
    args = ap.parse_args()
    manifest = process_batch(Path(args.candidate_csv), Path(args.output_dir),
                             args.start_index, args.end_index, args.delay_seconds,
                             args.max_retries, args.timeout,
                             authorization_confirmed=args.authorization_confirmed,
                             authorization_reference=args.authorization_reference)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 2 if manifest["failed_or_invalid"] else 0


if __name__ == "__main__":
    sys.exit(main())
