# JUICED Platform — Engineering Status

## Repository scope

The repository currently contains the rental-policy, rental-lifecycle, smart-bank
authorization reference modules, a disabled hardware adapter, and an Android
payment-companion source project.

The production API service, database, owner dashboard, and cabinet-controller
protocol are not yet implemented in this repository.

## Verified in GitHub Actions

- Android Gradle compilation and the TS58 `armeabi-v7a` dependency check passed in multiple recent CI runs.
- The latest Android run has passed compilation and ABI verification; its emulator smoke test and APK artifact upload are still in progress.
- Backend regression tests and their CI workflow have been added on `work/backend-test-coverage`. The first run failed because pytest was not yet declared as a dependency; a corrected run is queued. Do not report a passing backend test count until that run completes.

## Implemented safety logic (source-level; not hardware validation)

- Rental clock activation requires a matching, confirmed dispense event.
- Expiry becomes pending until a separate output-disabled acknowledgement is received.
- Smart-bank authorization rejects invalid signatures, wrong-bank grants, expired grants, and untrusted clocks.
- The default hardware adapter rejects physical release and return commands.

## Not yet verified / not production-ready

- Successful backend regression CI run.
- Full backend API deployment, persistent database, authentication, and operator endpoints.
- Stripe Terminal sandbox payment end-to-end with webhook-backed rental reconciliation.
- Actual TS58 + Reader M2 Bluetooth discovery, connection, and payment on the physical kiosk.
- Actual cabinet controller protocol and battery release/return acknowledgements.
- Owner dashboard, location management, advertising management, and production monitoring.

## Release rule

Do not advertise JUICED as production-ready or enable physical battery release
until payment reconciliation, the cabinet protocol, electrical safety, and
physical-device integration gates have been verified.
