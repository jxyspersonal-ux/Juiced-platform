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


## SQLite backup and restore

The authoritative database is `JUICED_DB` (default: `backend/juiced.sqlite3`). On Render, the backend automatically treats the runtime as production using Render's documented `RENDER=true` environment variable. Elsewhere, set `JUICED_ENV=production` explicitly. In either case, set `JUICED_PERSISTENT_ROOT` to the actual mounted persistent-volume directory. Startup refuses to initialize the database if the root is missing, does not exist, or does not contain `JUICED_DB`. An explicit `JUICED_ENV` value takes precedence over automatic Render detection. Development keeps the local default.

Create a consistent backup while the service is running using SQLite's online backup API:

```bash
JUICED_DB=/var/data/juiced.sqlite3 \
JUICED_BACKUP_DIR=/secure-backups/juiced \
JUICED_BACKUP_RETENTION=14 \
python backend/backup.py backup
```

The destination directory and files are restricted to owner permissions where supported. Each backup is checked with SQLite `integrity_check` and `foreign_key_check`, and receives a JSON sidecar containing UTC creation time, byte size, SHA-256, SQLite user_version, and table count. Retention removes only older files matching the tool's own `juiced-*.sqlite3` naming pattern. Store the destination on a separate, access-controlled, encrypted backup volume or encrypted backup service; the utility does not implement encryption or off-site replication.

Restore rehearsal is deliberately non-destructive and refuses to overwrite an existing target:

```bash
python backend/backup.py restore-check \
  --backup /secure-backups/juiced/juiced-YYYYMMDDTHHMMSSZ-xxxxxxxx.sqlite3 \
  --target /var/data/restore-rehearsal/juiced.sqlite3
```

The restored copy is checked before it is published at the new target path. This command does not change `JUICED_DB`, restart the service, or replace a live database. An operator must separately review the restored copy, confirm schema/application compatibility, and follow an approved maintenance procedure before any live database replacement.

Set the backup cadence and retention based on the location's accepted recovery-point and recovery-time objectives. Until those values, encryption/access ownership, and off-site replication are configured and rehearsed for the selected host, do not claim a guaranteed RPO/RTO or treat local backups as disaster recovery.

### Scheduling and failure notification are deployment prerequisites

The backup command is a one-shot utility. It does not install or manage a scheduler, send notifications, or prove that a backup ran on a recurring cadence. Before production acceptance, the operator must select and configure a scheduler supported by the chosen host (for example, a host cron/systemd timer or a managed scheduled job), invoke the documented backup command with secrets supplied through the host's secret/environment configuration, and route every non-zero exit to an operator-visible monitoring or alerting destination. The selected schedule must match an approved recovery-point objective; retention, encrypted/off-site storage, and restore-rehearsal cadence must be documented for that host.

Validate the failure path in a disposable environment by forcing a backup command to fail and confirming that the configured alert reaches the responsible operator. Do not put database URLs, credentials, backup contents, or customer data in alert payloads or logs. Until the selected host's schedule and failure alert have both been configured and tested, recurring backup and operational notification are not implemented and Issue #51 remains open.

