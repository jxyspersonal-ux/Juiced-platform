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
export JUICED_ADMIN_TOKEN='$(python -c "import secrets; print(secrets.token_urlsafe(48))")'
export JUICED_DEVICE_TOKEN='$(python -c "import secrets; print(secrets.token_urlsafe(48))")'
export STRIPE_SECRET_KEY='sk_test_...'
export STRIPE_WEBHOOK_SECRET='whsec_...'
export STRIPE_TERMINAL_LOCATION_ID='tml_...'
uvicorn app.main:app --reload
```

Open `/admin/dashboard` for the owner console. Copy `.env.example` to `.env` and use Docker Compose for PostgreSQL. Never commit `.env`.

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

Docker Compose starts PostgreSQL and the API.

### Existing-database migration procedure

Do not apply migration files blindly or rerun them against an unknown schema. First identify the database and inspect the applied schema/version using the operator's migration records and the database catalog. Schedule a maintenance window and take a verified pre-change backup. For PostgreSQL, a custom-format backup can be created with:

```bash
pg_dump --format=custom --file="juiced-pre-migration.dump" "$DATABASE_URL"
```

Apply only migrations that are not already present, in numeric order, and stop on the first SQL error. For a database that has completed migrations 0001–0005, the remaining files on this branch are:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/migrations/0006_device_credentials.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/migrations/0007_machine_hardware_identity.sql
```

Migration 0006 creates per-machine credentials with a unique token hash and a foreign key to `machines.id`. Migration 0007 adds optional hardware identity fields. Do not run either file a second time: these SQL files are not declared idempotent. If the migration fails partway, stop and reconcile the actual schema before retrying; do not assume the database is unchanged.

After applying the migrations, run the read-only schema preflight from the repository root:

```bash
python -m pip install -r backend/requirements.txt
DATABASE_URL="$DATABASE_URL" python backend/scripts/check_device_credentials_migration.py
```

The preflight verifies the credential table and required columns, unique `token_hash`, `machine_id` foreign key, and machine lookup index. A passing preflight is necessary but does not replace the station-authentication regression suite. Run `python -m pytest backend/tests/test_device_auth.py backend/tests/test_api.py -q` before deploying code that depends on station credentials.

Rollback is a controlled database recovery, not an automatic reverse migration: preserve the pre-migration backup and rehearse restoring it to a separate database before considering any production recovery. Never overwrite the live database during a restore rehearsal. Record the migration files applied and the preflight result in the deployment change record.

Admin and device bearer tokens must each be independently generated random values of at least 32 characters; do not reuse them. Production still requires TLS termination, managed secrets, proper admin identity/MFA/roles, monitoring, backup and restore drills, and physical station verification.
