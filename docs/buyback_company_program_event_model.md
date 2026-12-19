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
