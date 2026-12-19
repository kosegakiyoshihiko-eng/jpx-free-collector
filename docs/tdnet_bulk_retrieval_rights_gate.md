# TDnet Bulk Retrieval Rights Gate

**Status: BLOCKED pending written permission or a valid license.**  
**Applies to:** bulk retrieval and secondary processing of TDnet disclosure PDFs, including automated AI extraction.

## Evidence reviewed

1. JPX website terms of use: https://www.jpx.co.jp/copyright/index.html
   - JPX information is protected by copyright.
   - Secondary use and redistribution require JPX permission, including non-commercial use.
   - The terms caution against high-frequency or high-load automated retrieval.
   - Generative-AI analysis must not infringe rights or conflict with the stated terms/purpose.
2. JPX TDnet information/service pages:
   - Public TDnet viewing and historical access routes have different availability and conditions.
   - The official TDnet API is a paid service; a free public web interface is not equivalent to permission for bulk automated extraction.
3. Yanoshin is treated only as a metadata/index source. Its redirect URL does not grant rights to the underlying TDnet PDF.

## Existing holdout artifact exposure review

The prior holdout run `50369131727` produced an artifact containing 50 source PDFs. The GitHub repository is public. This creates a potential redistribution/access-control issue that is separate from whether the source PDFs are publicly viewable on TDnet. No deletion, artifact-retention change, or repository-visibility change was made because that would destroy existing QA evidence or alter repository access. The artifact's public accessibility and retention should be reviewed by the owner; until then, do not link or redistribute the raw-PDF artifact. The holdout retrieval workflow is now fail-closed for future runs.

## Licensed alternative identified (not activated)

JPX launched the individual-investor J-Quants TDnet add-on on 2026-05-18. The current official product information states:
- TDnet disclosure index, document files, and bulk index download are available as an add-on;
- five years of historical TDnet data are included;
- the add-on is JPY 11,000/month and requires Light or higher (Light base plan currently JPY 1,650/month);
- the remote MCP endpoint is available across plans, including Free, and the official site describes use with supported generative-AI clients.

This is a potential licensed source route, not a free route. It is not activated: the project retains the existing no-new-paid-contract / no-authentication / no-data-routing constraint. Remote MCP availability does not by itself settle whether raw TDnet documents or derived data may be persisted in external cloud workspaces or sent to a particular AI provider. Those specific uses require confirmation under the applicable terms. Free-plan market data is only two years with a 12-week delay and cannot cover the project start in April 2022.

## Operational decision

Do not start a 28,912-document TDnet PDF download or automated secondary analysis until the project has documented permission covering:
- automated retrieval and request volume/rate;
- historical PDF access;
- storage and retention of the PDFs;
- text extraction and AI-assisted analysis;
- internal research use and any derivative outputs;
- redistribution or external publication, if any.

A checkbox or an operator's assumption is not evidence of permission. The workflow requires both an explicit authorization flag and a permission reference, and defaults to blocked.

## Allowed work while blocked

- Reuse existing artifacts and previously completed sample-audit results without initiating new TDnet retrieval.
- Develop and test PDF processing against synthetic fixtures, user-provided files, or files obtained from a source whose terms permit the intended use.
- Continue metadata-level universe research where the source terms permit it.
- Evaluate EDINET statutory filings and issuer-hosted IR documents separately, checking each source's own terms and coverage. These sources are not assumed to replace the full TDnet event universe.

## Implementation controls

- `scripts/download_buyback_candidate_pdfs.py` fails closed unless authorization is explicitly confirmed and a permission reference is supplied.
- `.github/workflows/download-buyback-candidate-pdfs.yml` defaults to `not_confirmed`, requires a permission reference, serializes workers, and uses a conservative request delay.
- `scripts/validate_buyback_holdout.py` and `.github/workflows/validate-buyback-holdout.yml` now require the same written-rights reference before fetching even a limited holdout sample; no new holdout fetch was run during this handoff.
- `scripts/process_buyback_pdf_batch.py` is source-agnostic and can process already-authorized PDF files without contacting TDnet.

## Reopening condition

G2 bulk acquisition may resume only after a written permission/license is located, its scope is checked against the conditions above, and the exact permission reference is entered in the workflow input and retained in the batch manifest.

Until then, G2 is **technically prepared but legally blocked**. No claim of full PDF coverage or alpha validation may be made.


## 2026-12-20 official /td/bulk specification reconciliation

The current J-Quants API v2 reference was rechecked on 2026-12-20:
- `GET /v2/td/bulk` returns the URL and lastUpdated timestamp for a gzip CSV containing the current five-year TDnet disclosure index.
- The returned download URL is valid for **15 minutes**. This endpoint-specific lifetime must not be confused with the separate generic `/v2/bulk/get` signed-URL flow, whose constraints may differ.
- The CSV is generated from the same index information as `/v2/td/list`; it does not provide a richer revision-history dataset.
- The CSV is regenerated daily. Corrections/deletions are reflected in the next day's CSV.
- The API does not provide pre-correction content, a full revision history, or a field linking a revised disclosure to its original disclosure.
- `DiscStatus` distinguishes current new/revision/delete handling state and `RevNo` is supplied, but these fields do not reconstruct the overwritten prior state.
- The API does not expose the timestamp at which J-Quants itself made an individual record available. Official TDnet `DiscDate`/`DiscTime` and downstream vendor availability must remain separate.
- The five-year index is rolling. The project start in April 2022 begins to age out around April 2027. If an existing add-on license is already active, preserve the current bulk snapshot locally before the oldest project dates expire. This does not authorize a new subscription.

Sources:
- Official Japanese specification: https://jpx-jquants.com/ja/spec/td-bulk
- Official English specification: https://jpx-jquants.com/en/spec/td-bulk
- Official /td/list specification: https://jpx-jquants.com/ja/spec/td-list
- Official plan/storage specification: https://jpx-jquants.com/ja/spec/data-spec
- JPXI add-on announcement and pricing: https://www.jpx.co.jp/english/corporate/news/news-releases/6020/20260518-01.html

Research implications:
1. A single current /td/bulk export can reconcile current official metadata and publication timestamps, but it cannot prove what an overwritten same-DiscNo row looked like before correction/deletion.
2. Historical point-in-time reconstruction must preserve each acquired daily bulk snapshot with retrieval timestamp, API `lastUpdated`, file size, SHA-256, and exact source plan/license reference. Do not overwrite prior snapshots.
3. Future daily snapshots can preserve changes prospectively; they cannot recreate pre-snapshot revision states already omitted by the provider.
4. Reconcile current official and third-party indexes with exact normalized code + date + title and retain multiplicity/revision/delete statuses. Never equate a third-party ID with official `DiscNo` without a demonstrated mapping.
5. Official publication time is not vendor availability time. Strategy execution must use the official timestamp plus a separately pre-registered executable-entry policy.

**Current gate unchanged:** no API authentication, bulk download, new subscription, payment, or external AI routing was performed. Account/add-on status remains unknown. The current add-on is JPY 11,000/month (tax included), requires Light or higher; Light base is JPY 1,650/month. No purchase is authorized. G1 official reconciliation remains blocked until an existing valid license or explicit authorization is established. G2 PDF retrieval remains separately rights-blocked.

## 2026-12-20 snapshot-diff and cursor caveats

Further clarification from the current official v2 references:
- When the disclosure content itself is corrected, a new DiscNo is generally assigned. The original DiscNo and original file can remain retrievable within the five-year period.
- Some index-only changes (for example Title or DiscItems) can occur without a new DiscNo. If the same DiscNo is revised/deleted, the current row is overwritten with the latest DiscStatus/RevNo; the pre-change index row is not supplied.
- The /td/bulk CSV is regenerated daily. Rows still being updated at generation time may contain intermediate values.
- Cursor-based incremental retrieval with a discItems or other filter may omit deleted rows or rows whose public item codes changed. To capture changes, retrieve cursor increments without filters and reconcile by DiscNo; also compare the daily bulk because corrections/deletions to records disclosed before the current day are not returned by cursor.
- A current DiscStatus=delete row is an explicit delete status. A DiscNo absent from a later rolling snapshot is not proof of deletion: it may have aged out, been omitted, or reflect another index correction.

A local-only snapshot comparator was added:
- scripts/compare_tdnet_bulk_snapshots.py
- tests/test_compare_tdnet_bulk_snapshots.py
- .github/workflows/test-compare-tdnet-bulk-snapshots.yml
It compares two locally archived gzip CSV snapshots by unique DiscNo, records added IDs, same-ID field changes and unchanged IDs, and separately lists IDs absent from the newer snapshot without labeling them deleted. Duplicate DiscNo keys block the comparison. The output retains old/new metadata rows locally for the changed records; no API calls or external uploads are performed.

Synthetic Run 50527921356 — PASS. It verifies new IDs, same-ID title/status changes, rolling-window absence semantics, duplicate-key fail-closed behavior, increasing snapshot timestamps, and input file immutability.

Sources:
- Official /td/bulk correction and cursor rules: https://jpx-jquants.com/ja/spec/td-bulk
- Official /td/list correction rules: https://jpx-jquants.com/ja/spec/td-list
- Official /td/files original-file retrieval and deletion behavior: https://jpx-jquants.com/en/spec/td-files
- Snapshot diff utility: https://github.com/kosegakiyoshihiko-eng/jpx-free-collector/blob/audit/fix-buyback-title-keywords/scripts/compare_tdnet_bulk_snapshots.py
- Synthetic test: https://github.com/kosegakiyoshihiko-eng/jpx-free-collector/actions/runs/50527921356

This comparator preserves only changes observed between snapshots actually acquired by the user. It cannot recreate provider states that were already overwritten before the first archived snapshot.

## 2026-12-20 J-Quants provider-side correction log and TDnet file retrieval boundaries

The official Data Correction History and Known Issues page is a separate source from the TDnet index itself. JPXI states that when J-Quants adds or overwrites data because of provider-side deficiencies/omissions, the correction history is listed on that page; the API/CSV does not expose the correction history or pre-correction data. The page currently lists examples of corrections to other datasets, but its existence establishes an additional completeness check for any later TDnet-related correction notice.

Operational implication:
- For each official bulk archive cycle, record the current Data Correction History and Known Issues page version/snapshot date alongside the bulk snapshot, and review new entries that target TDnet or disclosure files.
- Do not assume the bulk CSV's own DiscStatus/RevNo covers provider-side data repair history.
- No webhook, ETag, or version number is provided for dataset update completion. Bulk is generated daily (official timing guide says around 26:00; timing may change and is not guaranteed). Retain API lastUpdated separately from local retrieved_at.
- The index/list is near-real-time but has delivery lag; J-Quants does not provide each record's vendor-availability timestamp.

TDnet file retrieval details relevant to G2:
- /v2/td/files provides PDF/XBRL URLs for a DiscNo; URLs expire in 15 minutes and data is available for five years from disclosure date.
- If a correction is published under a new DiscNo, the original DiscNo can still retrieve the original file within the five-year window.
- If the same DiscNo is deleted on TDnet, /td/files returns files=null after deletion is reflected; a short delay may occur between index deletion and file removal. A null file response can also mean transfer delay/no file/no matching file type, so it must not be interpreted as deletion without DiscStatus and retry/reconciliation evidence.
- Previously issued URLs can stop working after deletion.

Sources:
- Data Correction History and Known Issues: https://jpx-jquants.com/en/spec/fix-data-info
- TDnet /td/files: https://jpx-jquants.com/en/spec/td-files
- Update timing: https://jpx-jquants.com/en/spec/data-update
- TDnet /td/bulk: https://jpx-jquants.com/ja/spec/td-bulk

No new API access, download, authentication, subscription, or payment was performed.
