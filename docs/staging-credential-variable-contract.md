# Staging credential and environment-variable contract

This document records the safe interpretation of JUICED staging credentials. It does not provision credentials, change a Render service, or authorize a physical-device test.

## Do not treat similarly named variables as aliases

| Variable / value | Purpose | Where it belongs | Must not be used as |
|---|---|---|---|
| `JUICED_ADMIN_TOKEN` | Backend administrative authorization | Backend secret configuration only | A kiosk/station credential or Stripe credential |
| `JUICED_DEVICE_TOKEN` | Legacy compatibility input only when the backend's explicit legacy mode is enabled; it does not establish a registered station identity | Backend configuration only; keep legacy mode disabled unless a separately reviewed staging exception is approved | Proof of station identity or a replacement for a station-bound credential |
| `JUICED_PAYMENT_DEVICE_TOKEN` | Not a recognized station-credential variable in the current documented backend contract | Do not configure as a substitute without an explicit code change and review | An alias for `JUICED_DEVICE_TOKEN`, an admin token, or a station-bound token |
| Station-bound device credential | Authenticates one registered physical station and must resolve to that station's stable identity | Provision through the reviewed station-credential flow; provide only to the intended device through the approved secure setup path | A shared fleet-wide secret, admin token, or payment-provider secret |
| `STRIPE_SECRET_KEY` | Stripe server API authentication | Backend secret configuration only | A device credential or webhook signing secret |
| `STRIPE_WEBHOOK_SECRET` | Verifies Stripe webhook signatures | Backend webhook configuration only | A Stripe API key or station credential |
| `STRIPE_TERMINAL_LOCATION_ID` | Identifies the Stripe Terminal location | Backend/payment configuration; expose only where the approved Terminal client flow requires its non-secret identifier | A credential or bearer token |

## Required staging checks

1. Confirm the exact Render service and database intended for the TS58. Different Render services must be treated as separate identity and rental environments.
2. Confirm the backend version and its supported authentication mode before setting any token variable.
3. Provision a stable station DID and a credential bound to that station using the reviewed administrative provisioning flow. Do not invent a provisioning URL or manually insert a plaintext token into the database.
4. Confirm the backend stores only a one-way token hash and reveals the issued credential only once through the approved provisioning response.
5. From the intended staging service, authenticate the device and verify that its identity response resolves to the expected machine ID and station DID.
6. Confirm a credential issued for another station is rejected for this station, and that revoked credentials fail closed.
7. Keep the admin token, Stripe secret key, and webhook signing secret off the Android APK, kiosk HTML/JavaScript, screenshots, support tickets, and logs.

## Fail-closed rules

- A Render variable named `JUICED_PAYMENT_DEVICE_TOKEN` by itself does not prove that a station has been provisioned or authenticated.
- Do not silently map `JUICED_PAYMENT_DEVICE_TOKEN` to `JUICED_DEVICE_TOKEN` or to a station-bound credential.
- Do not enable legacy token compatibility to make a staging mismatch appear to work. Legacy compatibility does not provide station identity.
- If the service, database, credential type, or station identity is uncertain, stop before checkout or Stripe Terminal initialization and resolve the configuration with the service owner.
- Do not rotate or revoke live credentials as part of this verification.

## Acceptance evidence to attach to the issue

Record only non-secret evidence: the Render service name, backend commit/version, the expected machine ID and station DID, a redacted successful identity response, and negative-test results for wrong-station and revoked credentials. Never record the bearer token or its hash in the issue.

## Scope and safety

This is a configuration contract, not proof that the current staging service is correctly configured. It does not authorize a production deployment, live Stripe charge, serial write, or battery release. Physical hardware actions remain disabled until the independent TS58 read-only protocol and safety gates have passed.
