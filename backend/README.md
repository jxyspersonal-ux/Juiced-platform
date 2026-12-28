# JUICED Backend

## Components

- FastAPI API service with separate admin and kiosk device authentication.
- SQLAlchemy persistence for machines, rentals, device callbacks and Stripe webhook event IDs.
- Stripe Terminal connection-token endpoint, server-created card-present PaymentIntents and signature-verified webhooks.
- TERMS HTTPS POST client and parser for JSON, form and raw device key:value callbacks.
- Owner dashboard MVP for machine/rental registration, revenue/activity, tracked battery inventory, station query and guarded dispense actions.
- PostgreSQL Docker Compose deployment with separate durable command worker; SQLite for local tests.

## Run locally

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export JUICED_ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
# Station credentials are provisioned per machine through the admin API.
# Do not set JUICED_DEVICE_TOKEN; it is legacy-only and grants no station identity.
export JUICED_ALLOW_LEGACY_DEVICE_TOKEN=false
export STRIPE_SECRET_KEY='sk_test_...'
export STRIPE_WEBHOOK_SECRET='whsec_...'
export STRIPE_TERMINAL_LOCATION_ID='tml_...'
uvicorn app.main:app --reload
```

Open `/admin/dashboard` for the owner console. Copy `.env.example` to `.env` and use Docker Compose for PostgreSQL. Never commit `.env`.

## Station credential provisioning and Render environment contract

The TS58 station credential is **not** a Render environment variable. It is a per-machine bearer token created by the admin provisioning endpoint, stored server-side only as a SHA-256 hash in `device_credentials`, and returned once to the operator. The kiosk uses that token in its Authorization header and verifies `GET /api/v1/device/identity` before Terminal initialization or customer checkout.

Environment variables have separate purposes:

- `JUICED_ADMIN_TOKEN`: administrative API bearer token. Never enter it into the TS58 kiosk.
- Station device token: per-machine credential returned once by `POST /api/v1/admin/machines/{machine_id}/device-credentials`; not an environment variable and not a fleet-wide shared secret.
- `JUICED_ALLOW_LEGACY_DEVICE_TOKEN`: temporary compatibility switch; defaults to `false` and must remain false for station-bound operation.
- `JUICED_DEVICE_TOKEN`: legacy shared-token value, read only when the compatibility switch is explicitly true. It returns no station identity and cannot authorize station-scoped routes.
- `JUICED_PAYMENT_DEVICE_TOKEN`: unsupported by this application; it is not read or mapped to a station credential. Do not alias it to another variable.
- `STRIPE_SECRET_KEY`: Stripe API secret key.
- `STRIPE_WEBHOOK_SECRET`: Stripe webhook signature verification secret.
- `STRIPE_TERMINAL_LOCATION_ID`: Stripe Terminal location identifier, not a secret and not a device credential.

After applying migrations `0006_device_credentials.sql` and `0007_customer_rental_requests.sql`, provision a machine with its stable station DID using the admin API, then issue its individual credential. Example (replace the host and machine/station values with the actual staging values):

```bash
export JUICED_API_URL="https://your-staging-api.example"
# JUICED_ADMIN_TOKEN must already be set securely in the operator shell.
curl -fsS -X POST "$JUICED_API_URL/api/v1/admin/machines" \
  -H "Authorization: Bearer $JUICED_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id":"ts58-staging-001","name":"TS58 staging","station_did":"REPLACE_WITH_SUPPLIER_DID","hardware_model":"TS58"}'

umask 077
curl -fsS -X POST "$JUICED_API_URL/api/v1/admin/machines/ts58-staging-001/device-credentials" \
  -H "Authorization: Bearer $JUICED_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"label":"TS58 staging kiosk"}' > ./ts58-station-credential-once.json

# Verify identity without printing the token. Keep the one-time file private.
DEVICE_TOKEN="$(python -c 'import json; print(json.load(open("ts58-station-credential-once.json"))["token"])')"
curl -fsS "$JUICED_API_URL/api/v1/device/identity" \
  -H "Authorization: Bearer $DEVICE_TOKEN"
unset DEVICE_TOKEN
```

The identity response must contain the expected `machine_id` and `station_did`. Only then enter that station token into the TS58 kiosk. Transfer and store the one-time JSON file securely, then remove it from temporary locations after the token is safely stored. Never paste tokens into GitHub, source files, issue comments, logs, or chat. Do not rotate or revoke a live credential during this documentation/test change.

For Render, configure `JUICED_ADMIN_TOKEN`, Stripe secrets, webhook secret, and Terminal location ID according to their individual purposes. Do not create `JUICED_PAYMENT_DEVICE_TOKEN` expecting it to authenticate the kiosk. Render's `JUICED_ALLOW_LEGACY_DEVICE_TOKEN` should remain `false`; no Render environment change is made by this PR.

## Payment and rental lifecycle

1. Admin creates a machine and rental. Each rental receives a unique numeric vendor ORDERID.
2. Kiosk obtains a Stripe Terminal connection token and a server-created card-present PaymentIntent.
3. Stripe webhook signature is verified and event ID persisted for duplicate protection.
4. On verified payment success, JUICED writes a durable station-command outbox record and returns from the Stripe webhook quickly. A separate worker sends the vendor cable-rental operation only if all vendor live-dispatch gates are enabled and verified.
5. The vendor API's code=0 means forwarded/accepted, not dispensed. JUICED waits for correlated `rent_confirm STATUS=1` using DIDINFO + ORDERID.
6. Rental clock starts only after both payment success and physical dispense confirmation.
7. `return_back` is correlated by DIDINFO and battery ID to close the rental. `return_key` is recorded as a failed return event.

The outbox worker locks each command, persists its one-shot attempt before network I/O and never automatically retries an ambiguous response. Docker Compose runs the API and worker as separate processes. The vendor requires more than 11 seconds between cable rental calls; JUICED enforces a 12-second station interval.

## Hardware release master safety gate

`JUICED_HARDWARE_RELEASE_ENABLED` defaults to `false` and must remain false during development, offline protocol validation, and sandbox payment testing. This master lock blocks command creation, worker dispatch, station command polling, and station acknowledgement even if a vendor or local transport flag is accidentally enabled. Do not enable it until supplier-approved protocol evidence, station mapping, physical safety review, and explicit release authorization are complete. `JUICED_LOCAL_HARDWARE_ENABLED` is a separate transport-mode switch and is not sufficient to authorize a release.

## Vendor live-dispatch gates

The TERMS adapter uses the documented POST URL pattern `/index.php?mod=controllers&act=mini_api_v2&opt=...` and fields AppID, SecretKey, did, cable and numeric orderid. Live dispatch remains blocked unless HTTPS endpoint, account credentials, POST form encoding and callback authentication have all been verified. Set `JUICED_VENDOR_ENABLED=true`, `JUICED_VENDOR_REQUEST_FORMAT_VERIFIED=true` and `JUICED_VENDOR_CALLBACK_AUTH_VERIFIED=true` only after supplier confirmation. The callback token must be agreed with the supplier.

## Tests and deployment

```bash
python -m pytest -q
```

Docker Compose starts PostgreSQL and the API. For existing databases, apply the forward-only SQL migrations in numeric order, once each: `0002_vendor_dispense_fields.sql`, `0003_dispense_request_state.sql`, `0004_device_command_outbox.sql`, `0005_battery_inventory.sql`, `0006_device_credentials.sql`, then `0007_customer_rental_requests.sql`. Back up the database first, verify each migration completed before applying the next, and do not blindly rerun a migration after an interrupted attempt; inspect the resulting tables, indexes, and constraints and reconcile manually. Migration `0006` creates the station-bound credential table required by device authentication. Migration `0007` creates the durable station-scoped customer checkout idempotency table and unique `(station_did, idempotency_key)` constraint. Fresh databases initialized from the current SQLAlchemy metadata must be checked against the same schema before deployment. Admin and device bearer tokens must each be independently generated random values of at least 32 characters; do not reuse them. Production still requires TLS termination, managed secrets, proper admin identity/MFA/roles, monitoring, backup and restore drills, and physical station verification.

## PostgreSQL backup and recovery

The Compose deployment uses PostgreSQL 16 and the persistent `juiced-postgres` volume. A persistent volume is not a backup. Follow [the PostgreSQL backup and restore runbook](OPERATIONS_BACKUP_RESTORE.md) to create a custom-format logical backup, verify its checksum/archive, and rehearse restoration into a separate database. Do not run rehearsal commands against the live database. Backup cadence, retention, encrypted off-host storage, and recovery objectives require explicit operator decisions; no schedule or recovery guarantee is configured by this documentation.

## Runtime health checks

- `GET /health` is a lightweight process liveness check. It does not prove that the database or a station is available.
- `GET /ready` executes a read-only `SELECT 1` against the configured database. It returns `200` only when the database can be reached and queried; otherwise it returns a generic `503` without exposing connection details. It never creates tables, runs migrations, seeds data, or changes records.
- Configure the hosting platform's liveness probe to use `/health` and its readiness/traffic-admission probe to use `/ready`. Station connectivity is reported separately and must not be inferred from either API endpoint.
