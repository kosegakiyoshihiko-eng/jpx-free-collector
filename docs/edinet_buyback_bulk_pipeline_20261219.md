# EDINET buyback bulk collector

## Objective
Collect the full population of EDINET **自己株券買付状況報告書** filings, rather than expanding the research by manually checking a few companies per turn.

## Official discovery rules
- EDINET API v2 document list: `GET /api/v2/documents.json?date=YYYY-MM-DD&type=2`.
- Required auth: `Subscription-Key`.
- Filter `docTypeCode=220` (original) and `230` (correction). These are the filing-type codes for 自己株券買付状況報告書 and 訂正自己株券買付状況報告書.
- Download the filing body as XBRL ZIP with `GET /api/v2/documents/{docID}?type=1` where `xbrlFlag=1`.
- Keep corrections as separate docIDs and retain `parentDocID`; never overwrite the original filing.
- EDINET FAQ says list data updates roughly once per minute; collector defaults to 60 seconds between date-list requests. It uses a conservative 3-second pause between document downloads, configurable locally.

## Implementation
`scripts/collect_edinet_buyback_filings.py`
- date-range incremental collector
- SQLite idempotency by docID
- original ZIP preservation and SHA-256
- ZIP integrity check
- metadata, filing type, EDINET code, securities code, form code, parent docID, XBRL/CSV/PDF flags
- no API key in code or CLI; read from `EDINET_API_KEY`
- metadata-only mode for safe dry-run
- no invented numeric extraction; XBRL parser is a separate validation gate

## Local use
```powershell
$env:EDINET_API_KEY = "<locally issued key>"
python scripts/collect_edinet_buyback_filings.py --start 2022-04-01 --end 2026-11-30 --out "D:\\IRCS\\EDINET_BUYBACK" --metadata-only
```
After reviewing the metadata count and document types, run without `--metadata-only` to download the original XBRL ZIPs.

## Known limits
- This chat did not access a user API key and did not call EDINET on the user's behalf.
- A metadata record is not a verified buyback amount.
- XBRL facts require form-specific context and taxonomy mapping; no amounts are admitted until that parser is tested against manually verified source PDFs.
- EDINET filing data and TDnet market disclosures are different event streams; reconcile by issuer, reporting period, decision date, and parent/correction references.
