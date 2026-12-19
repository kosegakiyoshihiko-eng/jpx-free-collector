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
