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

## SQLite persistence, backup, and restore

The API uses JUICED_DB (default: backend/juiced.sqlite3). For production, set JUICED_ENV=production, mount durable storage, set JUICED_PERSISTENT_DIR to that mount, and place JUICED_DB beneath it. Startup fails closed if the mount is missing or the database path is outside it. This verifies configuration, not the hosting provider's durability; confirm the mount is actually persistent in the selected hosting plan.

Use backend/backup_restore.py for a consistent SQLite online backup. It uses SQLite's backup API rather than copying a live database file:

```bash
python backend/backup_restore.py backup --source /var/data/juiced.sqlite3 --destination /var/data/backups --retain 30
python backend/backup_restore.py verify --backup /var/data/backups/juiced-YYYYMMDDTHHMMSSZ-XXXXXXXX.sqlite3
```

Backups are written with restrictive local permissions and a JSON manifest containing UTC creation time, file size, SHA-256, SQLite user_version, table inventory, and integrity result. Retention keeps the newest verified backup/manifest pairs. Store backups on a separate durable destination in production; encrypt the destination volume/object storage and restrict access at the storage layer. The helper does not implement custom encryption or upload to a remote provider.

Restore is deliberately non-destructive. First restore to a new, separate path, then inspect the restored data and run application/schema checks:

```bash
python backend/backup_restore.py restore-to --backup /var/data/backups/juiced-YYYYMMDDTHHMMSSZ-XXXXXXXX.sqlite3 --target /var/data/restore-rehearsal/juiced.sqlite3
```

The command refuses to overwrite an existing target. It never replaces the configured live database. Any later cutover requires a separate, explicit operator-approved maintenance procedure, a verified backup, and a rollback plan. Never rehearse against production data; use disposable fixtures.

Choose backup frequency and retention from an explicitly approved recovery-point objective (RPO) and recovery-time objective (RTO). No RPO/RTO guarantee is implied by these defaults. Monitor backup failures and periodically rehearse restores. Do not put backup files or manifests in source control.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.
