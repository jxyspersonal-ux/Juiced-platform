# PostgreSQL backup and restore runbook

This runbook applies to the Docker Compose deployment in the repository root. That deployment uses PostgreSQL 16 and the named `juiced-postgres` volume. It does **not** describe the SQLite database used by local tests or the default local-development configuration.

## Scope and safety

- Backups contain rental, payment-correlation, station credential, inventory, and audit data. Treat every backup as sensitive.
- Write backup files only to an encrypted, access-controlled destination. Restrict access to the operators who need recovery access.
- Do not put database passwords in command-line arguments, shell history, logs, or this repository. Use the existing protected Compose environment.
- A Docker volume is persistence, not a backup. It does not protect against volume deletion, host loss, corruption, or operator error.
- These steps do not run automatically, change production data, or authorize a production restore.
- Recovery-point and recovery-time objectives, backup frequency, retention period, encryption-key custody, and off-host destination must be selected by the operator. This repository does not claim an unconfigured schedule or retention guarantee.

## Create a consistent logical backup

Run from the repository root on a host with Docker Compose configured and the database service healthy.

```bash
set -euo pipefail
umask 077

BACKUP_DIR="${JUICED_BACKUP_DIR:-./private-backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="$BACKUP_DIR/juiced-$STAMP.dump"

docker compose exec -T db pg_dump -U juiced -d juiced --format=custom --no-owner --no-privileges > "$BACKUP"
test -s "$BACKUP"
docker compose exec -T db pg_restore --list < "$BACKUP" > "$BACKUP.list"
sha256sum "$BACKUP" > "$BACKUP.sha256"
stat --printf='%n %s bytes\n' "$BACKUP"
```

The custom-format dump is a transactionally consistent PostgreSQL logical backup. The restore-list check verifies that PostgreSQL can parse the archive directory; it is not a substitute for a restore rehearsal. Keep the dump, checksum, and generated listing together. Copy them to the approved encrypted off-host backup destination and verify the checksum again after transfer.

If any command fails, treat the backup as failed. Do not upload or label a partial file as a valid backup. Preserve diagnostic output without exposing credentials or customer data.

## Verify a backup archive

```bash
set -euo pipefail
BACKUP="./private-backups/juiced-REPLACE_WITH_TIMESTAMP.dump"
sha256sum --check "$BACKUP.sha256"
docker compose exec -T db pg_restore --list < "$BACKUP" >/dev/null
```

Run the checksum check against the exact backup file and its trusted checksum record. A checksum proves file consistency relative to that record; it does not prove the backup is complete, current, or restorable.

## Restore rehearsal into a separate database

A rehearsal must never target the live `juiced` database. The following creates a separate database inside the Compose PostgreSQL service. Choose a unique rehearsal database name and confirm it does not already exist.

```bash
set -euo pipefail
BACKUP="./private-backups/juiced-REPLACE_WITH_TIMESTAMP.dump"
RESTORE_DB="juiced_restore_check"

# Refuse to overwrite an existing database.
if docker compose exec -T db psql -U juiced -d postgres -tAc \
  "SELECT 1 FROM pg_database WHERE datname = '$RESTORE_DB'" | grep -q 1; then
  echo "Refusing to overwrite existing database: $RESTORE_DB" >&2
  exit 1
fi

docker compose exec -T db createdb -U juiced --template=template0 "$RESTORE_DB"
docker compose exec -T db pg_restore -U juiced -d "$RESTORE_DB" \
  --no-owner --no-privileges --exit-on-error < "$BACKUP"

docker compose exec -T db psql -U juiced -d "$RESTORE_DB" -v ON_ERROR_STOP=1 \
  -c "SELECT current_database(), current_setting('server_version');" \
  -c "SELECT to_regclass('public.rentals') AS rentals_table,
             to_regclass('public.machines') AS machines_table,
             to_regclass('public.device_events') AS device_events_table,
             to_regclass('public.stripe_events') AS stripe_events_table,
             to_regclass('public.device_credentials') AS device_credentials_table,
             to_regclass('public.customer_rental_requests') AS customer_rental_requests_table;" \
  -c "SELECT count(*) AS rental_rows FROM rentals;" \
  -c "SELECT count(*) AS machine_rows FROM machines;" \
  -c "SELECT count(*) AS device_event_rows FROM device_events;" \
  -c "SELECT count(*) AS stripe_event_rows FROM stripe_events;"
```

A successful `pg_restore` and non-null expected table names are necessary, but not sufficient. Compare row counts and selected non-secret operational records with the source backup's expected inventory where available. Validate schema/migration compatibility and application-level reads using a separately configured test process pointed only at `juiced_restore_check`. Do not print or export credential hashes, tokens, payment secrets, or customer data during verification.

The example assumes the current schema's table names. If a future migration renames a table, update this checklist as part of that migration. A restore rehearsal should also verify battery inventory and audit/event history, not only rentals.

## Cleanup after a rehearsal

Only after recording the rehearsal result and confirming the database name, an operator may remove the isolated rehearsal database:

```bash
docker compose exec -T db dropdb -U juiced --if-exists juiced_restore_check
```

Never substitute the live database name. Do not automate this cleanup against an operator-supplied arbitrary name.

## Live recovery

A live recovery is a separately approved maintenance operation, not part of a routine backup or rehearsal. Before any live restore:

1. Confirm the incident, target environment, exact backup timestamp, checksum, and authorized recovery operator.
2. Stop or isolate API and worker writes using the deployment's approved maintenance procedure.
3. Preserve the current database state separately before making any destructive change.
4. Restore and validate the selected backup in an isolated database first.
5. Obtain explicit approval for the live cutover and the expected data-loss window.
6. Use a reviewed, environment-specific cutover procedure. Do not run the rehearsal commands against the live database.
7. Re-enable services only after database readiness, application checks, and operator review succeed.

This repository does not provide an automated live restore command. Do not improvise one during an incident.

## Operational decisions still required

Before relying on backups for launch, record and approve:

- Backup cadence and owner.
- Retention duration and deletion policy.
- Encrypted off-host destination and access controls.
- Encryption-key backup and recovery ownership.
- Recovery-point objective (maximum acceptable data loss).
- Recovery-time objective (maximum acceptable service interruption).
- Restore-rehearsal cadence and evidence location.
- Alerting/notification path for backup and verification failures.

A backup process is not operationally verified until a restore rehearsal has completed successfully and its evidence is retained.
