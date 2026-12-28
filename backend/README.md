# JUICED Backend

Python 3.10+ reference backend for rental policy, device inventory, machine operations, operator workflows, and API integration.

## Source layout

- `app.py` — API application and operator endpoints.
- `rental_lifecycle.py` — evidence-based rental state transitions.
- `rental_policy.py` — extension and overdue fee calculations.
- `smart_bank.py` — signed authorization reference model for smart-bank firmware.
- `hardware_adapter.py` — fail-closed hardware abstraction boundary.
- `openapi.yaml` — API contract.
- `tests/` — automated backend tests.
- `dashboard.html` and `kiosk.html` — browser interfaces.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

The backend currently uses the Python standard library for its core runtime. The test suite requires pytest.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.

## Campaign media upload safety (first implementation slice)

The owner upload endpoint now validates file structure before making a creative available:

- Images are decoded with Pillow. The declared MIME type must match the detected format; truncated/corrupt images are rejected. Default limits are 8,192 pixels on either edge, 20 million pixels per frame, 100 GIF frames, and a 100-million-pixel cumulative animated-image decode budget.
- PDFs are parsed strictly with pypdf, encrypted files are rejected, and page count is limited to 200 by default.
- MP4/WebM files are inspected with the `ffprobe` executable. Install FFmpeg in the runtime image and configure `JUICED_FFPROBE_PATH` if it is not on PATH. Video uploads fail closed with HTTP 503 when the validator is unavailable; malformed containers are rejected.
- The per-file limit defaults to 50 MiB (`JUICED_AD_MEDIA_MAX_FILE_BYTES`). Total stored media defaults to 500 MiB (`JUICED_AD_MEDIA_TOTAL_BYTES`). Image/video/PDF validation limits can be adjusted through the `JUICED_AD_MEDIA_MAX_*` environment variables.
- Files receive generated opaque UUID names. The upload directory is restricted to owner access, writes are atomic, and a filesystem lock serializes total-quota checks across concurrent workers. A JSON sidecar records verified content type, size, SHA-256, and validation metadata.
- Asset responses use the recorded content type, `X-Content-Type-Options: nosniff`, and serve PDFs as attachments.

The orphan cleanup command uses a seven-day grace period by default (`JUICED_AD_MEDIA_ORPHAN_RETENTION_SECONDS`) and takes the same filesystem lock as upload and campaign creation. It queries campaign references while holding that lock, skips referenced files, and is dry-run by default:

```bash
cd backend
python cleanup_orphaned_ads.py
python cleanup_orphaned_ads.py --apply
```

Review the dry-run output before using `--apply`. Schedule it through the deployment host's approved scheduler only after persistent upload storage is configured. Existing legacy assets without sidecar metadata remain served only through a fixed extension-to-MIME allowlist.

This is the first implementation slice of issue #43. It adds validation, quota enforcement, safe serving, and a guarded orphan-cleanup command; external media URL lifecycle and deployment-specific scheduler configuration remain separate review items.

### Orphaned-upload retention

Use `python backend/cleanup_orphaned_media.py` to preview uploads older than the configured retention period that are not referenced by any campaign. The default retention is 72 hours and can be changed with `JUICED_ORPHAN_MEDIA_RETENTION_HOURS`. The command checks every campaign status, not just active campaigns, and serializes cleanup with campaign creation and upload writes using the same filesystem lock.

The command is **dry-run by default**. It prints candidate filenames and byte sizes without deleting anything. Actual deletion requires the explicit `--apply` flag, for example `python backend/cleanup_orphaned_media.py --older-than-hours 168 --apply`. Review a dry-run report before using `--apply`; do not schedule automatic deletion until retention policy and backup/recovery procedures are approved. This command is not run by application startup or by CI.
