from pathlib import Path

workflow = Path(".github/workflows/download-buyback-candidate-pdfs.yml").read_text(encoding="utf-8")

required = (
    'authorization_status:',
    'permission_reference:',
    'artifact_storage_status:',
    'artifact_storage_reference:',
    'BLOCKED: JPX bulk retrieval requires written permission or a valid license reference.',
    'BLOCKED: GitHub Actions artifact storage/transfer requires separate written permission or license coverage.',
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
    'candidate CSV SHA-256 mismatch; refusing to reuse cached PDFs',
    'resume ledger identity mismatch',
)
for item in required:
    assert item in workflow, f"workflow safety contract missing: {item}"

assert workflow.index("Enforce written JPX permission or license gate") < workflow.index(
    "Enforce separate GitHub artifact storage and transfer rights gate"
)
assert workflow.index("Enforce separate GitHub artifact storage and transfer rights gate") < workflow.index(
    "Preserve candidate CSV for worker jobs"
)
assert workflow.index("Upload PDF batch and failure ledger") < workflow.index(
    "Fail the job when download, processing or artifact upload is incomplete"
)
assert workflow.index('RESUME_MANIFEST="$(find resume -type f -name batch_manifest.json -print -quit)"') < workflow.index(
    'cp -a "$RESUME_BATCH_DIR/." buyback_pdf_batch/'
)
assert 'default: "not_confirmed"' in workflow

print("PASS: PDF workflow requires independent retrieval and GitHub artifact-storage approvals; batch/processing/upload failures cannot be reported as success")
