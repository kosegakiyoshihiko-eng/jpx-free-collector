# Buyback Company–Program–Disclosure Event Model

**Status:** Existing 21-program master and 31-event ledger are linked in part. Full-universe integration is not complete.

## Authoritative existing inputs

- Google Drive canonical program master (21 rows): https://drive.google.com/file/d/1rQ2FmBYv-7F96HXQ4DkYaAoZAaDcSiuN/view
- Monthly execution ledger (11 rows): https://drive.google.com/file/d/1uJUOkFeovJNo-05MFTn7mZkq4PJlmqHX/view
- Disclosure event ledger (31 rows): https://drive.google.com/file/d/1WQ1SO8NzT0VuAl6tI8vKQKdf1nZh-R-y/view
- Program coverage matrix (21 rows): https://drive.google.com/file/d/1RSyeHCPB3UKra2p6NQC7Dftn2SmewCMU/view

These are existing source artifacts. Do not recreate or overwrite them.

## Current verified state

- 21 unique canonical program IDs in the Drive master.
- 31 disclosure events; 12 are linked to 9 canonical programs and all 12 target IDs exist in the 21-row master.
- 19 events remain unlinked. Do not force a company-only join: a company may have multiple distinct buyback programs, and an execution/status disclosure without a verified resolution anchor is not sufficient to assign a program.
- 11 monthly execution rows cover two programs. Continuity is 9 PASS and 2 FIRST_SNAPSHOT; two rows carry source-reconciliation flags.
- Two partial GitHub registries contain 21 source rows representing 14 economic program keys. Seven source IDs are aliases; this partial audit does not replace the 21-row Drive master. Seven master programs have no row in those two partial registries.
- The current master marks all 21 programs `pitr_ready=false`, `price_join_ready=false`, and `backtest_allowed=false`.

## 2026-12-19 independent revalidation and fixes

The old and current full-history artifacts were compared by disclosure ID:
- `50378635443` and `50482654835` both contain exactly 390,289 all-disclosure rows and the same 390,289 unique IDs; all-disclosure additions/removals are zero.
- Candidate rows increased from 28,660 to 28,912: 252 added, zero removed.
- The 252 added rows have 26 distinct title forms. The largest groups are 100 `自己株式の市場買付に関するお知らせ`, 45 `自己株式の市場買付けに関するお知らせ`, 31 market-buyback plus completion notices, and 15/14 further market-buyback completion variants. Other additions include resolution, ToSTNeT, correction, and mixed buyback/cancellation titles.
- Title-level review indicates the expansion is directionally relevant; PDF-level event classification is still required.
- An older report's 28,662 baseline differs by two from the actual prior artifact's 28,660 rows; the original supporting evidence for 28,662 has not been recovered and the discrepancy remains open.

The original Drive CSVs were re-read and checked without overwriting them:

The original Drive CSVs were re-read and checked without overwriting them:
- canonical program master: 21 rows, 21 unique canonical program IDs;
- monthly execution ledger: 11 rows, 11 unique source disclosure IDs;
- disclosure event ledger: 31 rows, 31 unique disclosure IDs;
- coverage matrix: 21 rows, 21 unique program IDs.

The 11 monthly rows use source-specific IDs such as `BBP-TM-20260323-8766`, while the Drive master stores canonical IDs such as `BBP-TM-20260323`. A strict primary-ID-only join incorrectly marked these rows as missing programs. The integrity auditor now resolves only explicit `detail_registry_program_id` aliases or the shared `canonical_key`/`canonical_program_key`, preserves the source ID, and emits the resolved canonical ID. A regression test covers both alias and canonical-key resolution.

Revalidation against the original 11 rows:
- all 11 resolve to the two canonical programs already represented in the master;
- all 11 source disclosure IDs are absent from the 31-row event sample, so their source-event link remains `SOURCE_EVENT_NOT_IN_31_ROW_SAMPLE`; this is a sample-coverage gap, not a reason to fabricate event links;
- 2 monthly rows retain source-reconciliation flags;
- all 21 master programs remain `pitr_ready=false`, `price_join_ready=false`, and `backtest_allowed=false`.

CI evidence:
- PIT-universe plus canonical alias/monthly integration regression: GitHub Actions run `50491650310` PASS.
- PDF batch downloader, extraction/OCR, event admission, program-event and PIT regression suite: run `50491904398` PASS.
- PDF processing fixture: run `50491904403` PASS. The fixture was corrected to embed Japanese glyphs with PyMuPDF's built-in `japan` font; default Helvetica had replaced Japanese characters with dots and caused a false test failure.

Existing 50-document holdout evidence was reused, not recollected:
- Run `50369131727` retrieved 50 PDFs from 50 issuers with zero failed downloads and one OCR-assisted document.
- Four source-ground-truth test groups (10 + 10 + 10 + 20 documents) passed, including planned-versus-actual separation, ToSTNeT, issuer tender offers, corrections, and shareholder-side tender-offer exclusion.
- This is a 50-document parser regression sample, not proof that all 28,912 candidates have been processed or that all possible PDF layouts are covered.
- The old artifact's `summary.json` still labels parser results `FETCH_PASS_PARSER_UNVALIDATED`; the later 50-document manual audit passes are recorded in the Actions logs. This artifact-summary inconsistency remains a documentation defect to correct in a future validation run.

## 2026-12-19 PIT, code-key and market-join hardening

The point-in-time candidate panel now treats its input as the authoritative, already-screened candidate CSV. It no longer performs a second title-keyword filter. A regression fixture deliberately includes a candidate title outside the local keyword vocabulary and verifies that all 13/13 input IDs survive. Event output preserves:
- `source_company_code`: exact source value;
- `company_code`: normalized four-digit project key where the source is a five-digit code ending in zero;
- `market_data_code`: five-digit market-data key (four-digit numeric codes receive a trailing zero).

The separate broad PIT eligibility universe continues to retain the raw source code as `company_code`, and now also emits `source_company_code`, `normalized_company_code`, and `market_data_code`. It reports normalization collisions instead of silently merging raw identifiers. The synthetic regression deliberately includes both `1111` and `11110`; they map to the same normalized/market key but remain separate raw-code groups pending a stable issuer/security identity map. This is an explicit unresolved identity issue, not an automatic merge rule.

The verified-event-to-market-data join now uses `market_data_code` when present and normalizes four-digit numeric price/valuation keys to the corresponding five-digit market key. It still enforces:
- market capitalization strictly before the disclosure date;
- entry on the first issuer trading day strictly after the disclosure date;
- verified incremental actual amount only (never cumulative totals);
- duplicate price/valuation key rejection.

This join is not an alpha backtest and does not calculate forward returns.

Regression evidence on the current audit branch:
- `50492551387`: lossless candidate PIT panel, raw/canonical/market code outputs — PASS.
- `50492614496`: PIT eligibility, normalization collision diagnostics, and canonical program alias/monthly integration — PASS.
- `50492767907`: four/five-digit event-to-market join, lagged valuation, next-session entry, and duplicate-key rejection — PASS.
- `50492614485`: downloader, extraction/OCR, event admission, program-event and PIT regression suite — PASS.
- `50492614514`: PDF processing plus fail-closed holdout rights-gate regression — PASS.

## 2026-12-19 full-universe build from immutable TDnet metadata

The full metadata artifact `50482654835` was downloaded and independently re-hashed. The all-disclosure CSV, candidate CSV, manifest, daily audit and progress records reconcile:
- 390,289 all-disclosure rows / 390,289 unique IDs;
- 28,912 candidate rows / 28,912 unique IDs, all a subset of the all-disclosure IDs;
- 1,231 queried weekdays, zero error days, and 367 disclosures on 2026-12-18;
- all three source CSV/JSONL SHA-256 values match the artifact manifest.

The lossless candidate panel was built from the 28,912-row candidate CSV:
- 28,912/28,912 disclosure IDs retained (100%);
- 2,395 issuer-code groups;
- 22,068 issuer-month rows;
- 0 duplicate disclosure IDs.

A separate broad issuer-level self-share activity screen was built from the full 390,289-row all-disclosure CSV, not from the narrower buyback candidate CSV. This distinction is intentional:
- broad title screen through 2026-11-30: 44,096 events / 3,074 issuer codes;
- sequential issuer-level eligibility by 2026-11-30: 1,611 issuers;
- monthly eligibility snapshots: 125,357 rows;
- full history through 2026-12-18: 44,716 broad self-share-related rows / 3,087 issuer codes.

The previous report's 44,092 events / 1,609 eligible issuers used the narrower predicate `"自己株式" in title OR "自社株" in title`. The expanded screen adds exactly four alternate-title resolution notices:
- 947992 ニッコンHD;
- 1020511 大運;
- 1086452 ケイブ;
- 1253935 レシップHD.

These four rows increase the broad PIT screen from 44,092 to 44,096 and the sequentially eligible issuer count from 1,609 to 1,611 (the additional qualifying issuers are 93630 and 72130). This is a deliberate coverage expansion, not an unexplained artifact discrepancy. The four notices remain candidate events pending PDF verification.

A full-history source-name alias timeline was generated: 3,237 observed name episodes, with 146 issuer codes showing multiple source-name variants. These are TDnet/index display-name variants; they are not proof of legal-name changes, mergers, or successor relationships. Code remains the grouping key and no issuer succession is inferred.

A further PIT display issue was corrected: prior monthly snapshots and eligibility rows could use the modal company name from the entire future history. Outputs now use the last nonblank issuer name observed by the relevant event or month-end, and preserve its as-of timestamp. The cohort's descriptive display name is the first observed name, with observed variants retained separately.

**PIT qualification:** structural no-future-use checks pass against the third-party index timestamps. The source is Yanoshin's third-party TDnet index; exact publication-time provenance has not yet been independently verified against official TDnet historical records. Accordingly this is `STRUCTURAL_PASS_ON_THIRD_PARTY_TIMESTAMPS`, not final G6 acceptance.

The full-universe QA artifact records title-only classification and explicitly leaves actual buyback classification and alpha validation unproven. The generated artifacts are retained in GitHub Actions run `50494778191`; its SHA manifest was found to include a self-referential empty-file hash. The workflow has been corrected to exclude `SHA256SUMS` from its own manifest and independently verify all eight generated outputs; use the rerun artifact, not the earlier manifest, as the integrity reference.

## Known official-index coverage gap found by legacy-ledger crosswalk

The existing 31-row Drive disclosure-event ledger was cross-checked against the 390,289-row all-disclosure index and the 28,912-row candidate CSV:
- 29/31 event-ledger rows match the candidate CSV;
- one row is a preferred-share redemption (E-class preferred shares) present in the all-disclosure index but intentionally outside the common-share buyback candidate universe;
- one issuer-side common-share buyback completion disclosure for Daiseki Environmental Solution (17120) is absent from the third-party all-disclosure index.

The missing Daiseki document was opened directly from the official JPX disclosure URL:
`https://www2.jpx.co.jp/disc/17120/140120240607524142.pdf`
The official PDF states a 2024-06-07 publication date and identifies the 2024-05-22 board resolution. It reports the period execution of 30,000 shares / JPY 29,931,100, cumulative execution of 40,000 shares / JPY 39,825,400, and authorized limits of 40,000 shares / JPY 46,000,000. The corresponding resolution disclosure is present in the metadata as ID `1013280`; the existing canonical program is `BBP-DAISEKI-S-20240522`.

This is a confirmed example of a missing index record despite the successful 1,231-day collection and zero API error days. It demonstrates that internal collection consistency does not prove third-party index completeness.

A separate file `data/buyback_supplemental_disclosures.csv` now preserves the official PDF event without changing the 28,912-row candidate CSV:
- supplemental key: `SUPP-JPX-17120-20240607-140120240607524142`;
- no fabricated TDnet disclosure ID;
- publication date retained as date-only; publication time remains blank;
- official PDF SHA-256 remains uncomputed in the current runtime;
- canonical program link is documented, but the event is excluded from timestamped PIT and alpha until exact availability time and PDF hash are verified.

The full-universe workflow copies this supplement into the output artifact, checks that its resolution anchor exists, and records it as a known index-coverage gap. G1 is therefore **not yet closed**: the 28,912 metadata candidates are internally reconciled, but the source index is not proven exhaustive.

## Entity model

### Company

Stable issuer identity:
- Preserve original TDnet code exactly.
- Normalize four-digit codes to the project five-digit legacy key by appending `0`.
- Preserve both original and normalized codes.
- Company name is an alias/display attribute, not a join key.

### Program

One issuer-authorized repurchase program, not one issuer and not one monthly disclosure.

Canonical identity:
- Use the existing `program_id` in the 21-row Drive master.
- The economic key is normalized company code + resolution disclosure date.
- Preserve all source-specific program IDs in a separate alias map.
- Do not merge two programs from the same issuer merely because the company code matches.

Program fields must distinguish:
- resolution date and resolution disclosure ID;
- authorized share/amount limits;
- execution period;
- actual shares and actual amount;
- actual-data as-of date;
- source verification state;
- source reconciliation and metric review flags.

### Disclosure event

One TDnet/issuer disclosure document, keyed by unique disclosure ID.

Keep separate:
- publication timestamp (when the market could know the information);
- event/effective date (what period the information describes);
- event type (resolution, monthly execution, completion, correction, tender offer, ToSTNeT, etc.);
- planned values versus executed values;
- source PDF hash and parser version;
- evidence text/page references;
- classification/admission state;
- canonical program link and link evidence.

## Linking rules

1. A resolution disclosure creates or anchors a program.
2. Monthly status, execution, completion, and correction documents may link only when their issuer, dates, and documentary evidence identify the same program.
3. A correction must retain its target disclosure/program relationship; it must not silently replace the original record.
4. A company-code match alone never proves a program link.
5. If no resolution anchor exists, retain the event as `UNLINKED_NO_PROGRAM` or an explicit review state. Do not invent a program ID.
6. Planned limits, ToSTNeT plans, tender offers, preferred-share events, and actual execution must remain distinct event classes.
7. Source disagreements remain visible as source variants/holds; do not select the most convenient value.

## Point-in-time rules

- `known_at` is the public publication timestamp, not the period described by the document.
- A feature at time T may use only documents published at or before T.
- A monthly execution figure is not known before its disclosure publication time, even if the underlying purchases occurred earlier.
- Do not use final `actual_asof`, completion values, later corrections, or current master status to reconstruct an earlier information set.
- Store both `effective_at` and `known_at`; the backtest uses `known_at` for information availability.
- Retain original, corrected, and restated values with their publication timestamps.

## Completion criteria for G3/G6

- Every downloaded candidate has one disclosure-event record or an explicit download/parse failure record.
- Every event is either linked to a canonical program with evidence, excluded under a documented rule, or retained in a named unresolved state.
- Every program alias maps to exactly one canonical program; no duplicate economic programs remain.
- Monthly histories reconcile to source PDFs and have no unexplained continuity breaks.
- PIT panels are rebuilt from publication timestamps and pass future-information leakage tests.
- No program becomes `pitr_ready`, `price_join_ready`, or `backtest_allowed` until its required source, event, monthly, and market-data gates pass.

## Current disposition

G3 is **PARTIAL**. The 21/31/11 existing data model is coherent enough to reuse, but it is not the full 28,912-candidate event universe. G6 is **PARTIAL/BLOCKED** until the complete event set and point-in-time market data are available.
