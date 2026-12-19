# IRCS-BUYBACK-MARKET-DATA-JOIN-01 — J-Quants access gate

Status: specification prepared; no account connection, API authentication, subscription change, payment, or data download performed.

## 1. Point-in-time universe correction

The previous 1,623-issuer list was built using the full disclosure history through 2026-12-19 and then applied to earlier dates. That is future-conditioned sample selection and must not be used as a fixed historical universe.

Rebuilt sequentially from the full 390,289-row disclosure metadata artifact using the expanded broad self-share title screen:
- 3,074 issuers with self-share-related titles by 2026-11-30
- 44,096 disclosure rows by 2026-11-30; unique disclosure IDs 44,096
- 1,611 issuers pass the issuer-level title-activity screen by 2026-11-30
- 27,426 events occur at or after each issuer's eligibility timestamp
- 16,670 earlier events are retained for history but are not eligible under the issuer-level screen
- 125,357 issuer-month snapshots; 53,242 eligible snapshots

The earlier 44,092 / 1,609 / 27,410 / 16,682 counts used a narrower title predicate. The expanded screen adds four alternate-title resolution notices, which move two issuers over the screen threshold and add 16 post-eligibility events. The exact event-level supplement details remain in private Drive.

Eligibility rule, applied sequentially at each publication timestamp:
`resolution_candidate >= 1 AND (monthly_status_candidate >= 2 OR ToSTNeT_events >= 2)`

**Scope limitation:** this is an issuer-level title-activity screen, not program-level linkage and not PDF-confirmed buyback classification. It may count disclosures from multiple distinct programs of the same issuer. It must not be treated as a confirmed event-level buyback signal.

## 2. J-Quants source and endpoints

Preferred acquisition path is the official J-Quants API v2 Bulk CSV service:
- `/equities/bars/daily`
- `/equities/valuation`
- `/equities/master`
- `/indices/bars/daily/topix`
- `/bulk/list` and `/bulk/get`

Bulk CSV files are gzip-compressed. Signed download URLs are single-use and expire after five minutes. Bulk list/get requests count toward rate limits. Corrections may overwrite the same bulk file; pre-correction versions are not supplied. Therefore preserve local retrieval time, key, LastModified, byte size, and SHA-256.

Daily OHLC records include raw prices and adjusted prices/factors. Preserve both:
- raw O/H/L/C/Vo/Va for contemporaneous execution-price comparison
- AdjFactor and adjusted OHLC/volume for properly normalized return calculations

Adjusted histories may be recalculated retroactively after corporate actions. Do not treat today's adjusted historical price as the exact adjusted value that was visible on the original historical date.

Use valuation `MktCap` (million yen) as the consistent market-cap field. It is calculated using shares excluding treasury stock. Do not mix it with the OHLC-side market-cap calculation based on shares including treasury stock.

**Valuation PIT timing:** the official valuation spec says the API is normally updated around 16:30 JST daily and uses that date's closing price. Financial-result disclosures are generally reflected from the following business day's data. Per-record J-Quants availability timestamps are not provided. For a disclosure on date D, the joiner therefore uses only a valuation row dated strictly before D and excludes the event-date valuation. A prior-session row is expected to have been available around 16:30 on its own date, but its exact actual availability is not proven.

**Entry policy:** the current joiner uses the first post-disclosure issuer session with a positive open and positive volume. Zero-volume/invalid-open rows are skipped; if no such bar exists, the event remains unjoined. This is a daily-bar executability proxy, not proof of an actual order fill. The baseline is a conservative delayed-entry policy, not necessarily the first executable opportunity for a disclosure made before market close. It must not be labelled "first executable price." Same-day entry requires verified official publication time and intraday data.

Historical master snapshots can return delisted companies for dates on which they were listed. The API does not directly supply listing/delisting dates or predecessor/successor lineage; reconstruct from dated master snapshots and maintain explicit code/name/merger lineage.

## 3. Project-specific plan assessment

This buyback panel begins in 2022-04. Allowing approximately 60 trading days of pre-event price/market-cap history implies an acquisition start around 2022-01.

As of 2026-12-19:
- Free: two years with 12-week delay — insufficient for the complete historical period.
- Light: five years — appears sufficient for this project-specific 2022-01 to 2026-11 window if acquired before the rolling window advances.
- Standard: ten years — required by the separate CP022 historical price reconstruction beginning 2018-10; not automatically required for this buyback project.
- Premium: twenty years — no evidence that it is needed here.

Official listed monthly prices (tax included, previously confirmed in IRCS J-Quants evaluation): Free ¥0, Light ¥1,650, Standard ¥3,300, Premium ¥16,500. Current user subscription is unknown. No plan change or payment has been made.

## 4. Data-rights gate — no external AI routing

Existing IRCS reports already identified J-Quants' personal-use restrictions, deletion obligations after cancellation, and unresolved treatment of processed data/external AI services.

Until JPXI gives written clarification:
- Do not route raw J-Quants data through Remote MCP into ChatGPT/Work Cloud.
- Do not upload raw or row-level derived J-Quants data to GitHub, Drive, or ChatGPT.
- Do not assume aggregates, features, model coefficients, or backtest tables may be retained or sent to an external AI.
- Do not sign up, upgrade, or pay without the user's explicit approval.

A local-PC-only API/CLI acquisition and computation workflow is a candidate architecture, not a confirmed legal interpretation. The user should manually submit any JPXI inquiry; no inquiry was sent automatically.

### 4.2 Existing Stooq-derived local catalog

The historical local daily-price catalog is reported to have been built from Stooq data. The official Stooq terms page currently serves a JavaScript verification page in this research environment, so its full terms text could not be independently read. Recent secondary summaries of Stooq's own download notice/terms report personal-use-only restrictions, prohibition of commercial use, and redistribution only with Stooq's consent:
- https://stockmarketstack.com/tools/stooq
- https://fxmacrodata.com/articles/fxmacrodata-vs-stooq
- Official terms endpoint: https://stooq.com/terms.html (JavaScript verification prevented text extraction)

Operationally, treat the existing Stooq-derived data as **local personal-use only** until the official terms are independently confirmed:
- Do not upload the SQLite DB, raw OHLCV, or row-level derived price data to GitHub, Drive, or ChatGPT.
- Do not publish or redistribute the 2,395-code coverage CSV/JSON from the local audit without written permission.
- The new audit script is local-only and does not send data anywhere. Its output should remain on the user's PC pending rights confirmation.
- No new Stooq bulk downloads or automated requests are initiated by this project.

This does not block local personal analysis if permitted by the applicable terms; it blocks treating the Stooq dataset as an externally shareable research data source.

## 5. Official TDnet publication-time reconciliation

The official J-Quants TDnet add-on exposes the authoritative TDnet publication date/time in the index:
- `/v2/td/list` returns `DiscNo`, `Code`, `Name`, `DiscDate`, `DiscTime`, `Title`, `DiscStatus`, `RevNo`, `DiscItems`, and `Docs`.
- JPX/J-Quants explicitly describes `DiscDate` as the official TDnet disclosure date and `DiscTime` as the official TDnet disclosure time (JST).
- `/v2/td/bulk` supplies a gzip CSV for the full five-year index, with the same fields and granularity as `/td/list`.
- The index includes all TDnet disclosure categories for issuers listed on the domestic exchanges covered by J-Quants.
- The J-Quants API does **not** provide the timestamp at which J-Quants itself made each record available. Official TDnet publication time and downstream vendor availability time must remain separate fields.
- Same-DiscNo revisions/deletions overwrite the current index row with `DiscStatus=revision/delete`; older pre-revision values and full revision history are not provided. New disclosure documents generally receive a new DiscNo.

This is the preferred way to validate the Yanoshin third-party `publication_datetime` used by the current PIT build. It is stronger than comparing two Yanoshin runs. The five-year rolling window currently includes the project start (2022-04); that oldest portion will begin aging out around April 2027. If the account already has the TDnet add-on, the official bulk index should be acquired and archived locally before that window expires.

Current official J-Quants pricing (checked 2026-12-20): the TDnet/Company Disclosure add-on is **¥11,000/month including tax**, requires a paid Light-or-higher base plan, and is not available on Free. Light base is ¥1,650/month, so a new Light+TDnet combination would be ¥12,650/month. User's current plan/add-on status is unknown. Do not purchase or upgrade under this project; use only if already subscribed or after explicit approval. This is separate from the older standalone JPX TDnet API service, whose 2023 guide lists a ¥70,000/month base fee plus document-count charges.

No API key was requested or stored, no connection was attempted, and no plan was changed.

A local-only comparator was added:
- `scripts/audit_tdnet_official_index.py`
- Input: official J-Quants `/td/bulk` CSV/JSON export and the existing Yanoshin all-disclosures CSV.
- Exact match key: normalized code + publication date + normalized title, multiset-aware.
- Outputs: official-only, third-party-only, timestamp differences, ambiguous multiplicities, fuzzy-title diagnostics, and buyback-title subsets.
- Fuzzy matches are diagnostic only and are never auto-linked.
- The tool performs no network calls and writes only to the caller's local output directory.

Synthetic regression runs `50506734441` and `50506892713` — PASS. The latest run additionally tests direct ingestion of the official gzip-compressed `/td/bulk` CSV. It covers exact match, one-minute timestamp difference, official-only/third-party-only rows, fuzzy title diagnostics, duplicates, revision/delete states, date-only rows, JSON/CSV inputs, and source immutability.

**Acceptance boundary:** an official `DiscDate/DiscTime` match validates the event's official publication timestamp; it does not establish the time Yanoshin or J-Quants exposed the record to their own API clients. For strategy entry, use the official publication time plus a separately defined conservative execution rule (e.g. next executable market session); do not infer vendor availability from the index timestamp.

## 6. Buyback-specific local daily-catalog coverage audit

A separate read-only script, `scripts/audit_buyback_daily_catalog.py`, is now available for local execution against the existing SQLite daily catalog. It accepts the `issuer_cohort.csv` from the clean full-universe artifact and:
- enumerates candidate market-data codes (currently 2,395);
- inspects SQLite table schemas and direct code/date columns;
- checks code aliases, including four/five-digit variants and common .T/TSE prefixes;
- reports per-code row counts, date coverage, duplicate code/date pairs, missing direct matches, and ambiguous/multiple stored aliases;
- writes metadata-only JSON/CSV outputs and never prints OHLCV values.

The source database is opened with SQLite `mode=ro` and `PRAGMA query_only=ON`. The script does not modify tables, indexes, database pages, WAL checkpoints, or source files. If the catalog stores internal series IDs rather than a direct code/date pair, it now detects schema-only candidate joins between daily tables (`instrument_id`/`series_id` + date + OHLCV) and issuer master tables (same ID + code). It does not execute or accept such joins automatically; effective dates, code reuse, mergers/successions and uniqueness must be independently checked.

Synthetic regression runs `50496553485` and `50507104988` passed: direct-series match, missing-series status, multiple stored aliases, ambiguous 4/5-digit mapping, no price-value output, and source database hash unchanged.

**The real local database has not been read by this Work Cloud session.** The local audit must run on the user's PC against:
`existing user-local catalog.sqlite3 path (recorded in the private Drive handoff)`
using the clean full-universe artifact's `lossless_panel/issuer_cohort.csv`. No DB copy or raw prices should be uploaded to GitHub/Drive/ChatGPT. Return only the metadata-only audit output if its source terms permit sharing.

## 7. Current execution status

- Dynamic point-in-time universe builder: implemented.
- Synthetic no-lookahead regression: PASS (GitHub Actions run 50450039592).
- J-Quants connector/API action in this ChatGPT session: unavailable.
- Account plan/authentication: unknown.
- Data acquisition: not run.
- Market-data backtest: not started.

## 8. Next gate

Before any acquisition, establish the user's current J-Quants plan and whether the account's data rights permit local processing and the intended retention/analysis workflow. Never request or store the API key in chat. If access is confirmed, the key should remain in a local environment variable on the user's PC.


## 9. 2026-12-20 full-universe PIT and program-linkage expansion

### 9.1 PIT classifier correction and dense month-end panel

The full-universe run `50513833763` passed after two classification corrections:
- Japanese hiragana `取得にかかる事項の決定` is now recognized as a resolution candidate (previously some such titles were incorrectly left as `other_buyback_related_review`).
- KDDI's combined `自己株式の取得及び自己株式の公開買付け` board decision is a resolution candidate; tender-offer results are a separate `tender_offer_result` event type rather than being conflated with monthly market-purchase notices.

As-of 2026-11-30, the corrected broad PIT panel contains 44,096 unique disclosure events and 1,628 sequentially eligible issuers. 27,611 events are at/after their issuer-level eligibility timestamp; 16,485 earlier events remain excluded from signal use. The classifier revision changed 24 event classifications and added 11 eligible issuers versus the preceding classifier. This remains an issuer-level title-activity screen, not a confirmed program or PDF-verified buyback universe.

The lossless candidate panel contains 28,912 events across 2,395 issuer codes. A dense month-end panel was added: 87,099 issuer-month rows through 2026-11, including 65,455 zero-candidate months. Month-end rows are generated only for completed months; no December 2026 partial month is included. SHA-256 and independent key/count checks passed.

### 9.2 Seven additional source-reviewed programs

The cross-company source-reviewed registry has been expanded from 14 to **21 unique economic program groups**. Seven new programs were reconciled against issuer TDnet PDFs and/or EDINET filings:

| Issuer / resolution date | Limit | Verified actual | Share / amount utilization |
|---|---:|---:|---:|
| Daiseki S (1712), 2024-05-22 | 40,000 / ¥46.0m | 40,000 / ¥39.8254m | 100.00% / 86.58% |
| Inabata (8098), 2022-08-05 | 600,000 / ¥2.0bn | 600,000 / ¥1.4788bn | 100.00% / 73.94% |
| Inabata (8098), 2023-02-08 | 1,200,000 / ¥4.0bn | 1,200,000 / ¥3.3865bn | 100.00% / 84.66% |
| Ryukyu Bank (8399), 2024-05-10 | 431,000 / ¥500m | 388,600 / ¥499.918m | 90.16% / 99.98% |
| Ryukyu Bank (8399), 2025-05-13 | 450,000 / ¥500m | 443,600 / ¥499.9571m | 98.58% / 99.99% |
| KDDI (9433), 2026-05-12 | 146m / ¥300bn | 124,927,139 / ¥299,999,849,175 | 85.57% / 99.9999% |
| Atrae (6194), 2026-08-12 | 500,000 / ¥500m | 110,900 / ¥92.8236m | 22.18% / 18.56% |

Important source/interpretation qualifications:
- Inabata's 2023 program ID retains its legacy suffix `20230512` for referential stability, but the verified board resolution date is **2023-02-08**.
- Ryukyu Bank's 2025 program ID retains its legacy suffix `20250514`, but the verified resolution date is **2025-05-13**.
- KDDI's 2026 program is a **mixed tender-offer plus market-purchase** program. The final cumulative actual includes both execution methods; it must not be treated as a pure open-market buyback.
- Atrae's ¥92,823,600 actual is derived from the EDINET-reported components ¥58,662,500 + ¥34,161,100. The issuer's rounded ¥93m headline is not used as the exact amount.
- Daiseki's TDnet index row and its official PDF basename are two references to the same underlying completion disclosure; do not double count them.

The Google Sheets `Program Anchors` tab now contains resolution/completion IDs for these seven programs. The `Event Crosswalk` has been expanded to 58 unique rows: 56 match the candidate event universe, one is a non-candidate event, and one remains the known index-gap/official-PDF-only case. The new 27 rows include 7 exact resolution anchors, 4 documented execution/completion legs, and 16 status events that remain `HEURISTIC_REVIEW_REQUIRED`. The 21-program master still has 14 resolution-index IDs and 13 completion-index IDs; seven older programs remain issuer-PDF-only with no matching third-party index ID. All 21 remain `pitr_ready=false`, `price_join_ready=false`, `backtest_allowed=false`.

### 9.3 Full-universe candidate program linkage (local-only)

Added:
- `data/canonical_program_link_registry_20261220.csv` — 21 source-reviewed program records joined to Program Anchors.
- `scripts/build_full_universe_program_links.py` — local-only builder for all PIT event links and the candidate program master.
- `tests/test_full_universe_program_link_builder.py` and `.github/workflows/test-full-universe-program-link-builder.yml` — synthetic regression.

The builder was run locally against the 44,096-row sequential PIT event panel and the 21-row canonical registry. Independent checks confirmed:
- 44,096 input events and 44,096 unique output event IDs preserved.
- 4,342 title-screened resolution candidate events.
- 4,343 program-candidate master rows: 4,322 title-metadata-only candidate programs plus all 21 canonical registry programs.
- 20 canonical programs had an event anchor/link in the candidate index; one source-reviewed program with no candidate-index anchor was retained as a registry-only program.
- Every title-only candidate anchor remains low-confidence and review-required.
- No candidate program is granted backtest permission.

The row-level outputs `program_event_link_candidates.csv`, `program_candidate_master.csv`, and `program_linkage_summary.json` were kept local and were **not uploaded to GitHub, Drive, or ChatGPT**. The repository contains only the local-only processing code, canonical registry metadata, and synthetic tests. This is a candidate linkage dataset, not a PDF-complete program universe.

### 9.4 Linker safety corrections

The program linker now:
- treats title-only resolution anchors as low-confidence and review-required;
- validates explicit program IDs against a unique canonical registry program and issuer code;
- matches no-ID anchors by exact issuer + official resolution date when unique;
- fails closed when multiple canonical programs share the same issuer/date;
- prevents a registry-period match from overriding a newer overlapping active resolution candidate;
- preserves provisional confidence where actual amounts/shares remain unverified;
- normalizes 4/5-digit issuer codes before grouping and isolates missing-code events.

A unique issuer/date or program-period match is not permission to backtest. All candidate links remain subject to PDF/body review, event-time QA, and independent program-integrity checks.

### 9.5 Remaining high-priority work

1. Independently review the local 44,096-row link output, especially ambiguous/heuristic rows and the 20/21 canonical program matches.
2. Expand the source-reviewed registry beyond its curated 21-program subset. The 4,342 title-screened resolution anchors are not all verified buyback programs.
3. Reconcile the 11 monthly-source records that remain outside the 58-row Event Crosswalk.
4. Run the 2,395-code daily-catalog audit on the user's local SQLite database; the schema-only synthetic test is not a real DB audit.
5. If an existing J-Quants TDnet add-on is available, acquire the official five-year index locally before the 2022-04 retention window starts expiring around April 2027. No new subscription or payment is authorized.
6. Continue PDF extraction, program-level actual reconciliation, independent QA, and only then design a pre-registered cost-aware walk-forward test.

**No backtest or investment signal is approved.** The 21 source-reviewed programs are a curated validation set; the full candidate universe still requires program-level verification and market-data coverage.


### 9.6 2026-12-20 regression re-execution

Local synthetic regressions passed for:
- sequential PIT classifier and KDDI tender-offer event split;
- lossless event panel classifier;
- company-universe code/name normalization;
- program linker (4/5-digit codes, missing-code fail-closed, explicit IDs, unverified actuals, exact issuer/date anchor, ambiguous same-date registry, overlapping active programs);
- 21-program registry reconciliation and arithmetic;
- local-only full-universe program-link builder, including registry-only retention and duplicate-ID rejection.

The prior G5 schema-candidate audit, official TDnet gzip comparator, and verified event-to-market-data join synthetic regressions also passed. These are synthetic/code regressions only; no user-PC SQLite database, official five-year TDnet bulk file, or all 4,342 candidate PDFs have been inspected.


### 9.7 Tender-offer result linkage confidence correction

KDDI's 2026-06-10 tender-offer result index row (`1258221`) is now `HEURISTIC_REVIEW_REQUIRED`, not `DOCUMENTED_LINK`, because the result PDF body has not yet been independently parsed to confirm its governing resolution reference. The event remains classified as `tender_offer_result`; it is not merged into monthly market-purchase activity.

The linker now keeps period-only matches for `tender_offer_result`, `tender_offer_announcement`, and `tender_offer_or_application` at low confidence/review-required until a direct resolution-ID/date reference is confirmed. The 27 new Event Crosswalk rows therefore comprise 7 exact resolution anchors, 3 documented completion legs, and 17 heuristic/review-required events.

The full 44,096-event local link was rerun after this change. Independent checks again passed: 44,096 unique event IDs preserved, 4,343 candidate master rows, 21 canonical registry rows retained (20 event-linked + one registry-only), 4,322 title-only candidates remain low/review-required, and zero backtest permissions.


### 9.8 Monthly source ledger crosswalk closure

The 11 monthly-source disclosure IDs have now been added to the Event Crosswalk and mapped to the canonical program IDs in Program Anchors. The Event Crosswalk now contains 69 unique legacy IDs: 67 candidate-index matches, one non-candidate disclosure, and one known index-gap/official-PDF-only case. All 11/11 Monthly Sources IDs are now represented in the crosswalk.

Two Monthly Sources rows retain `source_reconciliation_required=true`. Program membership is recorded separately from actual-amount reconciliation; this crosswalk update does not close the two amount/source discrepancies and does not authorize those rows for backtesting.


Monthly-source crosswalk rows preserve missingness: publication datetime/title are copied only when present in the source ledger. Reporting period or actual-as-of dates are not substituted for disclosure publication timestamps. The two amount/source reconciliation flags remain open.
