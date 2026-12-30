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


### Scheduled backups and failure notification (host prerequisite)

The Python backup utility does not run a scheduler or send notifications itself. On a Linux host using systemd, one supported deployment pattern is a root-owned service and timer. The operator must install these units on the selected host, set the schedule to the approved RPO, and verify that the timer fires.

Example `/etc/systemd/system/juiced-backup.service`:

```ini
[Unit]
Description=JUICED verified SQLite backup
OnFailure=juiced-backup-alert@%n.service

[Service]
Type=oneshot
User=juiced
Group=juiced
EnvironmentFile=/etc/juiced/backup.env
WorkingDirectory=/opt/juiced
ExecStart=/usr/bin/python3 /opt/juiced/backend/backup.py backup
StandardOutput=journal
StandardError=journal
```

Example `/etc/systemd/system/juiced-backup.timer` (daily example only; choose the actual cadence from the accepted RPO):

```ini
[Unit]
Description=Schedule JUICED verified SQLite backups

[Timer]
OnCalendar=*-*-* 02:00:00
Persistent=true
RandomizedDelaySec=15m
Unit=juiced-backup.service

[Install]
WantedBy=timers.target
```

The operator must also install `juiced-backup-alert@.service` with an `ExecStart` that invokes the host's approved monitoring/paging integration, for example `/usr/local/libexec/juiced-backup-alert --unit=%i`. That host-owned notifier must send a sanitized alert containing the failed unit, host identifier, timestamp, and exit status; it must not include database contents, customer data, credentials, or full environment values. The notifier's credentials must be held in a root-readable secret store or protected environment file, not command-line arguments. Configure alert delivery and test it by intentionally running the service with an invalid backup destination in a disposable environment; verify both the non-zero backup exit and operator receipt of the alert.

Example root-owned `/etc/juiced/backup.env` (mode `0600`):

```ini
JUICED_ENV=production
JUICED_DB=/var/data/juiced.sqlite3
JUICED_PERSISTENT_ROOT=/var/data
JUICED_BACKUP_DIR=/secure-backups/juiced
JUICED_BACKUP_RETENTION=14
```

Set the actual paths and retention to the deployment's approved policy. The backup destination must be a separately access-controlled, encrypted volume/service; encryption, off-host replication, scheduler installation, and notification delivery are host responsibilities and are not implemented by this repository's Python utility. Protect the backup account and volume from application users. Do not mark Issue #51 operationally accepted until the selected host has a configured timer, a successful scheduled backup, a tested failure notification, and a restore rehearsal. No systemd units or alert integrations are installed by this documentation change.
