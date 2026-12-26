# JUICED Platform — Engineering Status

## Repository import

This repository contains the initial project documentation and source modules for the JUICED platform.

## Validated in the local source package

- Backend automated tests: 53 passed.
- Rental timing state machine requires physical dispense confirmation before starting a rental clock.
- Smart-bank authorization reference model fails closed for missing, invalid, wrong-bank, expired, or untrusted-clock grants.
- Hardware adapter default rejects physical release commands.

## Not yet verified

- Full backend deployment and production database configuration.
- Live Stripe Terminal payment flow and webhook reconciliation.
- Android APK compilation and 32-bit ARM dependency compatibility.
- Bluetooth connection and Stripe Reader M2 operation on the TS58 kiosk.
- Actual cabinet controller protocol and battery release/return acknowledgements.

## Release rule

Do not advertise the platform as production-ready until the unverified integration gates above pass on real hardware and Stripe test mode.
