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

Docker Compose starts PostgreSQL and the API. For existing databases, apply the forward-only SQL migrations in numeric order, once each: `0002_vendor_dispense_fields.sql`, `0003_dispense_request_state.sql`, `0004_device_command_outbox.sql`, `0005_battery_inventory.sql`, `0006_device_credentials.sql`, `0007_customer_rental_requests.sql`, then `0010_public_rental_rate_limits.sql`. Numbers `0008` and `0009` are reserved for the Stripe fee-reconciliation and adjustment-ledger migrations; if those files are present, apply them in order before `0010`. Back up the database first, verify each migration completed before applying the next, and do not blindly rerun a migration after an interrupted attempt; inspect the resulting tables, indexes, and constraints and reconcile manually. Migration `0006` creates the station-bound credential table required by device authentication. Migration `0007` creates the durable station-scoped customer checkout idempotency table and unique `(station_did, idempotency_key)` constraint. Fresh databases initialized from the current SQLAlchemy metadata must be checked against the same schema before deployment. Admin and device bearer tokens must each be independently generated random values of at least 32 characters; do not reuse them. Production still requires TLS termination, managed secrets, proper admin identity/MFA/roles, monitoring, backup and restore drills, and physical station verification.

## PostgreSQL backup and recovery

The Compose deployment uses PostgreSQL 16 and the persistent `juiced-postgres` volume. A persistent volume is not a backup. Follow [the PostgreSQL backup and restore runbook](OPERATIONS_BACKUP_RESTORE.md) to create a custom-format logical backup, verify its checksum/archive, and rehearse restoration into a separate database. Do not run rehearsal commands against the live database. Backup cadence, retention, encrypted off-host storage, and recovery objectives require explicit operator decisions; no schedule or recovery guarantee is configured by this documentation.

## Runtime health checks

- `GET /health` is a lightweight process liveness check. It does not prove that the database or a station is available.
- `GET /ready` executes a read-only `SELECT 1` against the configured database. It returns `200` only when the database can be reached and queried; otherwise it returns a generic `503` without exposing connection details. It never creates tables, runs migrations, seeds data, or changes records.
- Configure the hosting platform's liveness probe to use `/health` and its readiness/traffic-admission probe to use `/ready`. Station connectivity is reported separately and must not be inferred from either API endpoint.


### Public rental endpoint rate limits

Public quote and rental creation are throttled independently. Defaults per fixed 60-second window are 30 quotes/client, 120 quotes/station, 5 rental creates/client, and 20 rental creates/station. Tune with `JUICED_RATE_LIMIT_WINDOW_SECONDS`, `JUICED_QUOTE_CLIENT_LIMIT`, `JUICED_QUOTE_MACHINE_LIMIT`, `JUICED_RENTAL_CLIENT_LIMIT`, and `JUICED_RENTAL_MACHINE_LIMIT`. Generate one random `JUICED_RATE_LIMIT_HMAC_SECRET` of at least 32 characters and use the same secret on every API instance. Only HMAC digests of client IPs and machine IDs are stored in the limiter table.

Atomic database upserts make counters concurrency-safe across multiple API instances. Buckets are retained for the current and immediately preceding window; old rows are pruned during requests. Counters survive process restarts when the database is durable. Apply `0010_public_rental_rate_limits.sql` after every lower-numbered migration present in this checkout.

Client identity uses the direct TCP peer by default. `X-Forwarded-For` is ignored unless the direct peer belongs to a CIDR explicitly listed in `JUICED_TRUSTED_PROXY_CIDRS`. Configure only proxy networks JUICED operates. If the HMAC secret or database storage is unavailable, the endpoints fail closed with `503`. Excess traffic receives `429`, a stable `rate_limit_exceeded` error, and `Retry-After`. A matching existing idempotency key is resolved before rental throttling, preserving legitimate retries.
