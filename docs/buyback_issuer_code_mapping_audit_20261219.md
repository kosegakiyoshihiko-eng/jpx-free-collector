# BUYBACK issuer code and observed-name mapping audit

Date: 2026-12-19. Input: the 2022-04 to 2026-11 TDnet point-in-time event panel restricted to the 1,623-issuer buyback research candidate set.

## Findings

- 1,623 distinct source codes; all are 5-character alphanumeric strings and all end in reserve code `0`.
- Under the Securities Identification Code Committee rules, a stock code consists of a 4-character unique-name code plus a 1-character reserve code; ordinary shares (excluding new shares) are displayed with the unique-name code only. Reserve code 0 is the ordinary-share form. This supports a *format-based 4-character display-code candidate* for this sample, but does not itself prove historical listing, legal issuer continuity, or vendor master matching.
- Preserve the original 5-character source code. Do not apply generic right-truncation to codes with reserve codes 1-9.
- 1,715 observed name strings across 1,623 source codes. 91 codes have multiple observed names (92 additional name strings).
- 247 observed name strings match a market-segment prefix pattern (G/J/P/M); treat as label variants only, not proof of legal name change.
- The remaining variants include possible legal name changes (e.g. ミライトHD→ミライト・ワン, 日新製糖→ウェルネオシュガー, アイケイ→IKホールディングス) but event-feed first/last observation dates are not legal effective dates. Confirm with official master snapshots and issuer disclosures.
- Six previously duplicated company-month groups have 13 underlying event rows. All rows remain distinct by disclosure ID. The rebuilt panel has 25,451 unique issuer-month rows; event counts are summed from source disclosure IDs, not company-name groups.

## Official-source constraints

1. The official securities-code rule says existing stock codes are not changed/deleted (with a legacy pre-1993 exception for reuse of old gaps), and distinguishes 4-character unique-name code from 1-character reserve code. This is a code assignment rule, not a corporate-successor relationship database.
2. J-Quants `/equities/master` can return listed-issue snapshots for a requested historical date within plan coverage. However it does not provide listing/delisting dates, a delisted-company list, or explicit histories of code/name/market changes and predecessor-successor relations. Differences between dated snapshots can be used to infer changes, but require separate disclosure evidence.
3. JPX's current listed-issue CSV is updated monthly and includes delisted issues only for the last year. The annual Securities Code Book is described as covering around 7,000 issuers including delisted/ceased issuers; it is an annual publication, not a free daily historical master.

## Mapping policy

- `source_code_5`: immutable raw code from source.
- `display_code_candidate_4`: populated only when source code matches `[0-9A-Z]{4}0`.
- `issuer_key_candidate`: candidate internal key only; not a fully verified legal-entity ID.
- `observed_company_name`: retain every string and its first/last *observed disclosure timestamp*.
- `legal_name_effective_date`: unknown unless corroborated from official source.
- `market_segment_prefix_candidate`: heuristic only; do not strip or normalize away.
- Corporate successor/predecessor relationships are stored separately from name aliases.

## Decision

The 4-character display-code candidate is ready for a controlled join to the official master. The historical issuer master remains unverified. Block final canonical issuer mapping until effective-dated official snapshots / codebook and issuer disclosures are reconciled. No market-data backtest is authorized by this audit.
