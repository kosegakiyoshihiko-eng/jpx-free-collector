# Buyback monthly panel identity and key audit

Audit date: 2026-12-19  
Input: `buyback_company_monthly_panel_complete_months_202211_202611.csv`  
Scope: structural audit only; no source PDF reclassification and no mutation of the input.

## Result

| Check | Observed |
|---|---:|
| Rows | 25,457 |
| Unique issuer codes | 1,623 |
| Unique company-name strings | 1,715 |
| Issuers with multiple names | 91 |
| Additional name aliases | 92 |
| Event-month range | 2022-04 to 2026-11 |
| Distinct event months | 56 |
| Duplicate rows beyond first for (company_code,event_month) | 6 |
| Duplicate company-month groups | 6 |
| Missing values | 0 |
| partial_month=False | 25,457 |
| data_scope=disclosure_counts_only_not_buyback_amounts | 25,457 |

Every code in this extract is a 5-character alphanumeric identifier ending in `0`. Examples include `13010` (極洋), `13760` (カネコ種苗), `13770` (サカタのタネ), and `137A0` (Ｇ－Cocolive). This is consistent with a J-Quants-style local code representation, but the mapping to 4-character exchange display codes must be validated against the effective-dated official master. Do not blindly strip the trailing zero.

## Duplicate company-month groups

Six duplicated keys were found:
- 33230 / 2022-04: レカム vs Ｊ－レカム; cumulative status candidate differs.
- 43880 / 2025-12: エーアイ vs Ｇ－エーアイ; cumulative status candidate differs.
- 47480 / 2022-04: 構造計画 vs Ｊ－構造計画; cumulative status candidate differs.
- 60310 / 2026-09: ＺＥＴＡ vs Ｇ－ＺＥＴＡ; other buyback-related review count differs.
- 68620 / 2022-04: ミナトＨＤ vs Ｊ－ミナトＨＤ; cumulative status candidate differs.
- 77810 / 2022-04: 平山 vs Ｊ－平山; cumulative status candidate differs.

These are not safely removable duplicates. They indicate alias normalization or panel aggregation defects that must be reconciled to the underlying disclosure IDs before calculating event counts or cumulative counts. Do not sum, max, or arbitrarily retain either row.

## Implications for the market-data join

1. The proposed key `company_code + event_month` is not unique in the current panel. Enforce uniqueness only after alias resolution and source-event reconciliation.
2. Company names are not identifiers. 91 issuer codes have multiple names, likely including market-segment prefixes and issuer renames. Keep the raw name as an observation; resolve through a dated issuer-master table.
3. Preserve the 5-character source code and separately map it to the displayed code and vendor symbols with valid_from/valid_to, source, and evidence. Do not derive the display code by string slicing alone.
4. A missing company-month row cannot be converted to zero unless event-feed completeness for that company and month is independently established.
5. The panel stores disclosure counts/status candidates only. It contains no verified full-universe execution amounts or shares. Do not use these columns as buyback amount or actual execution pace.
6. Before backtesting, reconstruct event-level records with unique disclosure IDs, public timestamps, title/PDF hashes, classification status, and corrections/cancellations linked to the original event.

## Decision

**BLOCK market-data feature engineering on this panel as-is.** Continue with issuer identity mapping and event-level reconciliation. Price-data acquisition should wait until the existing daily SQLite catalog is independently audited; the local execution output is still pending.

Reproduction:
`python scripts/audit_buyback_monthly_panel.py <input.csv> --out panel_audit.json`
