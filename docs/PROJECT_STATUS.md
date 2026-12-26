# JUICED Platform — Engineering Status

## Implemented in development branch

- FastAPI backend with admin and kiosk device authentication.
- SQLAlchemy persistence for machines, rentals, device events and Stripe webhook event IDs.
- Stripe Terminal connection-token endpoint, server-created card-present PaymentIntents and signature-verified webhook processing.
- Verified payment success can automatically initiate a vendor dispense request when all vendor safety gates are explicitly enabled.
- Rental activation requires both payment success and correlated vendor dispense STATUS=1.
- Vendor TERMS HTTPS POST client for query, sync and cable-rental operations.
- Callback parser for JSON, form and raw device key:value payloads; plain-text success acknowledgement; heartbeat, rent and return correlation.
- Durable station-command outbox and separate worker; command-row locking, one-shot attempts and per-station 12-second interval.
- Kiosk polls the authenticated rental-status endpoint after card processing and displays ACTIVE only after webhook plus station confirmation.
- PostgreSQL Docker Compose deployment, SQLite local testing, database migrations 0002–0004 and owner dashboard MVP.
- Owner dashboard supports machine registration, rental creation, revenue/activity views, station query and guarded dispense requests.
- Backend regression suite: 23 tests passed in GitHub Actions on the prior verified code checkpoint; newer auto-dispatch and idempotency changes are awaiting their next CI result.

## Android

- Gradle compilation and TS58 armeabi-v7a dependency verification passed in multiple CI runs.
- Android app now exposes separate simulated-reader discovery and physical Bluetooth Reader M2 discovery.
- Previous headless emulator run failed because the hosted runner did not expose emulator-5554. A retry uses a headless API 29 emulator and preserves the APK artifact even if smoke testing fails.
- Retrieved earlier APK is compile/ABI verified but predates the physical-reader button and is not the final build.
- Latest Android CI run is pending.

## External verification and release gates

- Vendor live dispatch is disabled until the supplier confirms HTTPS endpoint, credentials, POST form encoding and callback authentication. Set the three vendor enable/verification flags only after confirmation.
- Stripe sandbox requires actual test secret, webhook signing secret and Terminal Location to run end-to-end.
- Physical Reader M2 Bluetooth pairing and card-present test on the actual TS58 kiosk remain unverified.
- Actual cabinet dispense and return behavior, fault handling and electrical safety must be tested on the physical station.
- Admin authentication is a shared bearer token in this MVP; production requires individual identity, MFA, roles and audit trail.
- Apply migrations on existing databases; verify backup/restore, HTTPS hosting, monitoring and alerting.

## Release rule

Do not enable live Stripe mode or vendor dispatch, or advertise production readiness, until external vendor confirmation, physical device testing, production security, monitoring and recovery drills are complete.
