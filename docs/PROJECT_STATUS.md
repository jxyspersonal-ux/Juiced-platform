# JUICED Platform — Engineering Status

## Implemented in development branch

- FastAPI backend with admin and kiosk device authentication.
- SQLAlchemy persistence for machines, rentals, device events and Stripe webhook event IDs.
- Stripe Terminal connection-token endpoint and server-created card-present PaymentIntents.
- Signature-verified Stripe webhook processing and duplicate event protection.
- Rental activation requires both payment success and correlated vendor dispense STATUS=1.
- Vendor TERMS HTTPS POST client for documented query, sync and cable-rental operations; live dispatch gated by explicit account verification.
- Callback parser for JSON, form and raw device key:value payloads; plain-text success acknowledgement; rent/return/heartbeat correlation.
- PostgreSQL Docker Compose deployment and SQLite local development.
- Owner dashboard MVP for machines, rentals, payment states, revenue and guarded station actions.
- Automated backend regression suite: **23 passed** in GitHub Actions.

## Android

- Gradle compilation and TS58 armeabi-v7a dependency verification passed on main.
- Debug APK artifact exists from Android build run #15 (before emulator smoke test was added).
- Emulator smoke test in run #16 failed because the hosted runner never exposed emulator-5554; build and ABI steps passed.
- A headless API 29 emulator retry has been added on the development PR and is awaiting CI result.
- The retrieved APK is a compile/ABI-verified debug build, not yet emulator-smoke-tested.

## Not production-ready

- Live TERMS dispatch remains disabled until vendor confirms form encoding and callback authentication.
- Stripe sandbox end-to-end requires configured test secret, webhook secret and Terminal Location.
- Actual Reader M2 Bluetooth and card-present test on the TS58 kiosk remains unverified.
- Physical battery dispensing/return must be tested on the actual station; no remote CI test can establish mechanical/electrical safety.
- Admin authentication is currently a shared bearer token; production requires proper user identity, MFA, roles and audit trail.
- Apply database migration to existing deployments and test backup/restore.
- HTTPS hosting, monitoring, alerting and production secret management are still required.

## Release rule

Do not enable live Stripe mode or live vendor dispatch, or advertise production readiness, until the external vendor confirmations, physical device tests, security controls, monitoring and recovery drills are complete.
