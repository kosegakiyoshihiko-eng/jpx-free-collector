# IRCS-BUYBACK-MARKET-DATA-JOIN-01 — J-Quants access gate

Status: specification prepared; no account connection, API authentication, subscription change, payment, or data download performed.

## 1. Point-in-time universe correction

The previous 1,623-issuer list was built using the full disclosure history through 2026-12-19 and then applied to earlier dates. That is future-conditioned sample selection and must not be used as a fixed historical universe.

Rebuilt sequentially from actual disclosure timestamps:
- 3,074 issuers with self-share-related titles by 2026-11-30
- 44,092 disclosure rows by 2026-11-30; unique disclosure IDs 44,092
- 1,609 issuers become eligible by 2026-11-30
- 27,410 events occur at or after each issuer's eligibility timestamp
- 16,682 earlier events are retained for history but cannot be treated as eligible buyback signals
- 14 additional issuers only satisfy the rule after 2026-11-30 and by 2026-12-19; excluded from the 2026-11-30 cutoff sample

Eligibility rule, applied sequentially at each publication timestamp:
`resolution_candidate >= 1 AND (monthly_status_candidate >= 2 OR ToSTNeT_events >= 2)`

This remains a title-metadata screen, not PDF-confirmed buyback classification.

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

## 5. Current execution status

- Dynamic point-in-time universe builder: implemented.
- Synthetic no-lookahead regression: PASS (GitHub Actions run 50450039592).
- J-Quants connector/API action in this ChatGPT session: unavailable.
- Account plan/authentication: unknown.
- Data acquisition: not run.
- Market-data backtest: not started.

## 6. Next gate

Before any acquisition, establish the user's current J-Quants plan and whether the account's data rights permit local processing and the intended retention/analysis workflow. Never request or store the API key in chat. If access is confirmed, the key should remain in a local environment variable on the user's PC.
