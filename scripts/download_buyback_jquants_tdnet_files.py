#!/usr/bin/env python3
"""Download TDnet full-text PDFs through the official J-Quants /td/files API.

Input must be the unique exact-match crosswalk produced by
audit_tdnet_official_index.py. This script never follows HTTP redirects from the
API or signed file URL; unexpected redirects fail closed pending host review.
The API key is read only from JQUANTS_API_KEY and is never written to outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import ipaddress
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

API_ENDPOINT = "https://api.jquants.com/v2/td/files"
USER_AGENT = "IRCS-BUYBACK-DATA-PIPELINE/1.0"
REQUIRED_FIELDS = {
    "official_disc_no", "third_party_id", "company_code", "company_name",
    "disc_date", "official_disc_time", "title", "disc_status", "rev_no",
    "is_buyback_title", "match_rule",
}


class RejectRedirectHandler(HTTPRedirectHandler):
    """Do not follow redirects until the official file-host behavior is verified."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("unexpected HTTP redirect; refusing to follow unverified file host")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_id(value: str) -> str:
    result = re.sub(r"[^A-Za-z0-9_-]", "_", str(value or ""))
    if not result:
        raise ValueError("missing or invalid disclosure ID")
    return result


def validate_pdf_url(url: str) -> str:
    parsed = urlsplit(str(url or "").strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("J-Quants PDF URL must be HTTPS and contain no credentials")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local")):
        raise ValueError("J-Quants PDF URL host is local/private")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and not ip.is_global:
        raise ValueError("J-Quants PDF URL must not target a private/reserved IP")
    return host


def fetch_jquants_pdf_url(disc_no: str, api_key: str, timeout: int = 30):
    if not re.fullmatch(r"\d{14}", str(disc_no or "")):
        raise ValueError("official DiscNo must be exactly 14 digits")
    if not api_key:
        raise PermissionError("JQUANTS_API_KEY environment variable is required")
    query = urlencode({"discNo": disc_no, "docs": "g"})
    req = Request(
        f"{API_ENDPOINT}?{query}",
        headers={"x-api-key": api_key, "Accept": "application/json", "User-Agent": USER_AGENT},
    )
    opener = build_opener(RejectRedirectHandler())
    with opener.open(req, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
        http_status = getattr(response, "status", 200)
    if str(payload.get("discNo", "")) != str(disc_no):
        raise ValueError("J-Quants /td/files response DiscNo mismatch")
    files = payload.get("files")
    if files is None:
        return None, http_status
    url = files.get("pdf") if isinstance(files, dict) else None
    if not url:
        return None, http_status
    host = validate_pdf_url(url)
    return {"url": url, "host": host}, http_status


def download_jquants_pdf(url: str, timeout: int = 45):
    host = validate_pdf_url(url)
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf"})
    opener = build_opener(RejectRedirectHandler())
    with opener.open(req, timeout=timeout) as response:
        data = response.read()
        status = getattr(response, "status", 200)
        content_type = response.headers.get("Content-Type", "")
    if not isinstance(data, bytes) or b"%PDF-" not in data[:1024]:
        raise ValueError(f"J-Quants file response is not a PDF (content-type={content_type})")
    return data, status, content_type, host


def add_calendar_years(value: date, years: int) -> date:
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, month=2, day=28)


def retention_window_metadata(candidate_rows: list[dict], as_of_date: date | None = None) -> dict:
    if not candidate_rows:
        raise ValueError("candidate rows are empty")
    today = as_of_date or datetime.now(ZoneInfo("Asia/Tokyo")).date()
    dates = [date.fromisoformat(str(row["disc_date"])) for row in candidate_rows]
    oldest = min(dates)
    expiry = add_calendar_years(oldest, 5)
    days = (expiry - today).days
    priority = (
        "EXPIRED_OR_OUTSIDE_WINDOW" if days < 0
        else "URGENT_WITHIN_180_DAYS" if days <= 180
        else "NORMAL"
    )
    return {
        "source_retention_years": 5,
        "oldest_disclosure_date": oldest.isoformat(),
        "estimated_earliest_retention_expiry_date": expiry.isoformat(),
        "estimated_days_until_earliest_expiry_at_run": days,
        "retention_priority": priority,
        "retention_expiry_is_date_estimate": True,
    }


def load_candidate_rows(candidate_csv: Path):
    with Path(candidate_csv).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("official exact-match candidate CSV is empty")
    missing = REQUIRED_FIELDS - set(rows[0])
    if missing:
        raise ValueError("official crosswalk missing required columns: " + ", ".join(sorted(missing)))
    disc_nos = [str(r.get("official_disc_no", "")).strip() for r in rows]
    third_ids = [str(r.get("third_party_id", "")).strip() for r in rows]
    if any(not re.fullmatch(r"\d{14}", x) for x in disc_nos):
        raise ValueError("every candidate must have a valid 14-digit official DiscNo")
    for row, disc_no in zip(rows, disc_nos):
        expected_date = f"{disc_no[:4]}-{disc_no[4:6]}-{disc_no[6:8]}"
        if str(row.get("disc_date", "")).strip() != expected_date:
            raise ValueError("candidate DiscDate does not match official DiscNo date")
    if any(not x for x in third_ids) or len(third_ids) != len(set(third_ids)):
        raise ValueError("third-party IDs must be non-empty and unique")
    for row in rows:
        if str(row.get("disc_status", "")).strip().lower() not in {"new", "revision", "delete"}:
            raise ValueError("official DiscStatus must be new, revision or delete")
        if str(row.get("is_buyback_title", "")).strip().lower() not in {"true", "false", "1", "0", "yes", "no"}:
            raise ValueError("is_buyback_title must be an explicit boolean value")
    if len(disc_nos) != len(set(disc_nos)):
        raise ValueError("official DiscNo values must be unique; ambiguous crosswalk is not downloadable")
    if any(str(r.get("match_rule", "")) != "UNIQUE_EXACT_CODE_DATE_TITLE" for r in rows):
        raise ValueError("only unique exact code/date/title crosswalk rows are downloadable")
    return rows


def load_resume_ledger(output_dir: Path, candidate_sha: str, candidate_rows: list[dict]):
    manifest_path = output_dir / "batch_manifest.json"
    ledger_path = output_dir / "results.csv"
    if not manifest_path.exists() and not ledger_path.exists():
        return {}
    if not manifest_path.is_file() or not ledger_path.is_file():
        raise ValueError("incomplete J-Quants resume state: manifest and results.csv required")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("source_method") != "JQUANTS_V2_TD_FILES" or manifest.get("schema_version") != "1.2":
        raise ValueError("resume manifest source/schema mismatch")
    if manifest.get("candidate_csv_sha256") != candidate_sha:
        raise ValueError("candidate CSV SHA-256 mismatch; refusing to reuse J-Quants PDF cache")
    if manifest.get("candidate_rows_total") != len(candidate_rows):
        raise ValueError("candidate row count mismatch; refusing to reuse J-Quants PDF cache")
    ledger_bytes = ledger_path.read_bytes()
    if manifest.get("results_csv_sha256") != sha256_bytes(ledger_bytes):
        raise ValueError("J-Quants resume ledger SHA-256 mismatch")
    with ledger_path.open(encoding="utf-8-sig", newline="") as f:
        prior_rows = list(csv.DictReader(f))
    prior_by_index = {}
    identity_fields = (
        "official_disc_no", "third_party_id", "company_code", "company_name",
        "disc_date", "official_disc_time", "title", "disc_status", "rev_no",
        "is_buyback_title", "match_rule",
    )
    for prior in prior_rows:
        try:
            index = int(prior.get("candidate_index", ""))
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid resume candidate_index") from exc
        if index in prior_by_index or not (0 <= index < len(candidate_rows)):
            raise ValueError("duplicate or out-of-range resume candidate_index")
        if any(str(prior.get(k, "")) != str(candidate_rows[index].get(k, "")) for k in identity_fields):
            raise ValueError(f"resume candidate identity mismatch at index {index}")
        prior_by_index[index] = prior
    return prior_by_index


def process_batch(candidate_csv: Path, output_dir: Path, start_index: int, end_index: int,
                  api_key: str, authorization_confirmed: bool = False,
                  authorization_reference: str = "", delay_seconds: float = 1.0,
                  max_retries: int = 3, timeout: int = 45,
                  api_fn=fetch_jquants_pdf_url, download_fn=download_jquants_pdf,
                  sleep_fn=time.sleep, as_of_date: date | None = None):
    if not authorization_confirmed or not str(authorization_reference).strip():
        raise PermissionError(
            "J-Quants TDnet add-on authorization and a non-secret license reference are required"
        )
    if not api_key:
        raise PermissionError("JQUANTS_API_KEY environment variable is required")
    if max_retries < 1 or timeout < 1 or delay_seconds < 0:
        raise ValueError("max_retries/timeout must be positive and delay_seconds non-negative")
    rows = load_candidate_rows(candidate_csv)
    retention = retention_window_metadata(rows, as_of_date=as_of_date)
    if not (0 <= start_index < end_index <= len(rows)):
        raise ValueError(f"invalid half-open range [{start_index}, {end_index}) for {len(rows)} candidates")
    candidate_sha = sha256_file(candidate_csv)
    resume = load_resume_ledger(output_dir, candidate_sha, rows)
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir = output_dir / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    results = []

    for index in range(start_index, end_index):
        row = rows[index]
        disc_no = str(row["official_disc_no"]).strip()
        record = {
            "candidate_index": index,
            "official_disc_no": disc_no,
            "third_party_id": row["third_party_id"],
            "company_code": row["company_code"],
            "company_name": row["company_name"],
            "disc_date": row["disc_date"],
            "official_disc_time": row["official_disc_time"],
            "title": row["title"],
            "disc_status": row["disc_status"],
            "rev_no": row["rev_no"],
            "is_buyback_title": row["is_buyback_title"],
            "match_rule": row["match_rule"],
            "status": "",
            "attempts": 0,
            "api_http_status": "",
            "file_http_status": "",
            "pdf_host": "",
            "pdf_path": "",
            "pdf_bytes": "",
            "pdf_sha256": "",
            "error": "",
        }
        if str(row["is_buyback_title"]).strip().lower() not in {"true", "1", "yes"}:
            record["status"] = "NOT_BUYBACK_TITLE_SKIP"
            results.append(record)
            continue
        if str(row["disc_status"]).strip().lower() == "delete":
            record["status"] = "OFFICIAL_DELETE_SKIP"
            results.append(record)
            continue

        expected_rel = Path("pdf") / f"{disc_no}.pdf"
        prior = resume.get(index)
        if prior and prior.get("status") in {"downloaded", "cached"}:
            if Path(str(prior.get("pdf_path", ""))) != expected_rel:
                raise ValueError(f"resume PDF path mismatch at candidate index {index}")
            cached = pdf_dir / f"{disc_no}.pdf"
            if cached.is_file():
                data = cached.read_bytes()
                digest = sha256_bytes(data)
                try:
                    expected_bytes = int(prior.get("pdf_bytes", 0) or 0)
                except (TypeError, ValueError):
                    expected_bytes = 0
                if (b"%PDF-" in data[:1024] and digest == str(prior.get("pdf_sha256", ""))
                        and len(data) == expected_bytes):
                    record.update(status="cached", pdf_path=str(expected_rel),
                                  pdf_bytes=len(data), pdf_sha256=digest,
                                  pdf_host=prior.get("pdf_host", ""))
                    results.append(record)
                    continue

        errors = []
        for attempt in range(1, max_retries + 1):
            record["attempts"] = attempt
            try:
                link, api_status = api_fn(disc_no, api_key, timeout)
                record["api_http_status"] = api_status
                if link is None:
                    errors.append("J-Quants /td/files returned files=null or no full-PDF URL")
                    if attempt < max_retries:
                        sleep_fn(min(2 ** (attempt - 1), 8))
                        continue
                    record["status"] = "FILES_NULL_REVIEW_REQUIRED"
                    break
                data, file_status, content_type, host = download_fn(link["url"], timeout)
                if b"%PDF-" not in data[:1024]:
                    raise ValueError("PDF magic-byte validation failed")
                dest = pdf_dir / f"{disc_no}.pdf"
                temp = dest.with_suffix(".pdf.part")
                temp.write_bytes(data)
                temp.replace(dest)
                record.update(status="downloaded", file_http_status=file_status,
                              pdf_host=host, pdf_path=str(expected_rel),
                              pdf_bytes=len(data), pdf_sha256=sha256_bytes(data))
                break
            except (HTTPError, URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
                if attempt < max_retries:
                    sleep_fn(min(2 ** (attempt - 1), 8))
        else:
            record["status"] = "failed"
        if not record["status"]:
            record["status"] = "failed"
        if record["status"] in {"failed", "FILES_NULL_REVIEW_REQUIRED"}:
            record["error"] = " || ".join(errors)[-3000:]
        results.append(record)
        if delay_seconds > 0 and index + 1 < end_index:
            sleep_fn(delay_seconds)

    counts = dict(Counter(r["status"] for r in results))
    manifest = {
        "schema_version": "1.2",
        "source_method": "JQUANTS_V2_TD_FILES",
        "api_endpoint": API_ENDPOINT,
        "document_type": "g",
        "file_url_ttl_seconds": 900,
        **retention,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_csv": Path(candidate_csv).name,
        "candidate_csv_sha256": candidate_sha,
        "candidate_rows_total": len(rows),
        "start_index_inclusive": start_index,
        "end_index_exclusive": end_index,
        "processed_rows": len(results),
        "status_counts": counts,
        "downloaded_or_cached": counts.get("downloaded", 0) + counts.get("cached", 0),
        "failed_or_review": counts.get("failed", 0) + counts.get("FILES_NULL_REVIEW_REQUIRED", 0),
        "authorization_confirmed": True,
        "authorization_reference": authorization_reference,
        "api_key_present": True,
        "signed_download_url_storage": "not stored; only PDF host retained",
        "redirect_policy": "all redirects rejected pending explicit host verification",
    }
    with (output_dir / "results.jsonl").open("w", encoding="utf-8") as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    ledger_path = output_dir / "results.csv"
    if results:
        with ledger_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
    manifest["results_csv_sha256"] = sha256_file(ledger_path) if ledger_path.is_file() else ""
    (output_dir / "batch_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate-csv", required=True,
                    help="tdnet_official_exact_buyback_matches.csv or a strict subset")
    ap.add_argument("--start-index", type=int, required=True)
    ap.add_argument("--end-index", type=int, required=True, help="exclusive")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--delay-seconds", type=float, default=1.0)
    ap.add_argument("--max-retries", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=45)
    ap.add_argument("--authorization-confirmed", action="store_true")
    ap.add_argument("--authorization-reference", required=True,
                    help="non-secret reference to the active J-Quants TDnet add-on")
    args = ap.parse_args()
    api_key = os.environ.get("JQUANTS_API_KEY", "")
    manifest = process_batch(
        Path(args.candidate_csv), Path(args.output_dir),
        args.start_index, args.end_index, api_key,
        authorization_confirmed=args.authorization_confirmed,
        authorization_reference=args.authorization_reference,
        delay_seconds=args.delay_seconds, max_retries=args.max_retries,
        timeout=args.timeout,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 2 if manifest["failed_or_review"] else 0


if __name__ == "__main__":
    sys.exit(main())
