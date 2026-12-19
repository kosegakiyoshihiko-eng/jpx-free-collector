from pathlib import Path

workflow = Path(".github/workflows/download-buyback-candidate-pdfs.yml").read_text(encoding="utf-8")
downloader = Path("scripts/download_buyback_candidate_pdfs.py").read_text(encoding="utf-8")

required = (
    'authorization_status:',
    'permission_reference:',
    'direct_tdnet_permission_confirmed',
    'AUTHORIZATION_STATUS" != "direct_tdnet_permission_confirmed'
    'J-Quants /td/files add-on alone is NOT sufficient.',
    'legacy direct TDnet-host PDF retrieval requires written JPX permission or a TDnet API contract explicitly covering this route; a J-Quants /td/files add-on alone is not sufficient.',
    'artifact_storage_status:',
    'artifact_storage_reference:',
    'BLOCKED: legacy direct TDnet-host PDF retrieval requires written JPX permission or a TDnet API contract explicitly covering this route; a J-Quants /td/files add-on alone is not sufficient.',
    'BLOCKED: confirm private owner-only storage and provide an access-control reference.',
    'REPO_PRIVATE="$(gh api "repos/$REPOSITORY" --jq \'.private\')"',
    'if [ "$REPO_PRIVATE" != "true" ]; then',
    'if [ "$GITHUB_ACTOR" != "$GITHUB_REPOSITORY_OWNER" ]; then',
    'name: Preserve candidate CSV for worker jobs',
    'name: Upload PDF batch and failure ledger',
    'retention-days: 30',
    'name: Fail the job when download, processing or artifact upload is incomplete',
    'DOWNLOAD_EXIT_CODE',
    'PROCESS_EXIT_CODE',
    'UPLOAD_OUTCOME',
    'RESUME_MANIFEST="$(find resume -type f -name batch_manifest.json -print -quit)"',
    'test -f "$RESUME_BATCH_DIR/results.csv"',
    'cp -a "$RESUME_BATCH_DIR/." buyback_pdf_batch/',
 )
for item in required:
    assert item in workflow, f"workflow safety contract missing: {item}"

assert workflow.index("Enforce separate permission for legacy direct TDnet-host retrieval") < workflow.index(
    "Enforce private owner-only GitHub storage gate"
)
assert workflow.index("Enforce private owner-only GitHub storage gate") < workflow.index(
    "Preserve candidate CSV for worker jobs"
)
assert workflow.index("Upload PDF batch and failure ledger") < workflow.index(
    "Fail the job when download, processing or artifact upload is incomplete"
)
assert workflow.index('RESUME_MANIFEST="$(find resume -type f -name batch_manifest.json -print -quit)"') < workflow.index(
    'cp -a "$RESUME_BATCH_DIR/." buyback_pdf_batch/'
)
assert 'default: "not_confirmed"' in workflow
assert 'owner_only_confirmed' in workflow
assert 'separate written permission or license coverage' not in workflow
assert 'candidate CSV SHA-256 mismatch; refusing to reuse cached PDFs' in downloader
assert 'A J-Quants /td/files add-on alone does not authorize this workflow.' in downloader
assert 'resume ledger identity mismatch' in downloader
assert 'incomplete resume state' in downloader

print("PASS: PDF workflow requires JPXI retrieval rights plus private owner-only GitHub storage; resume ledgers are snapshot/hash-bound; batch/processing/upload failures cannot be reported as success")
