# JPX Free Collector

Public-repository GitHub Actions workflow for collecting JPX weekly investor-type data through Insyra 0.4.

## Run
1. Open Actions -> `JPX investor types (free)` -> Run workflow.
2. Download the artifact and inspect the CSV, manifest and SHA-256.

## Limitations
- This exports parsed data. Insyra's public DataTable API does not expose original JPX workbook bytes, so original-source workbook archiving is not implemented.
- The workflow has not yet run; no data acquisition success is claimed.
- Do not commit raw data, credentials, personal information or private files.
- Insyra is MIT licensed; JPX data reuse remains subject to JPX terms.
