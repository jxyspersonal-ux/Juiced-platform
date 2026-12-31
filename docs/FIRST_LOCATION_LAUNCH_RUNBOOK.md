# JUICED first-location launch runbook

Status: preparation checklist only. This document does not authorize production deployment, live charges, or physical battery release.

## 1. Launch gates

A location is not ready to accept customers until every applicable gate below is evidenced and signed off.

- [ ] The release candidate is identified by Git commit SHA and APK SHA-256.
- [ ] Backend and Android CI workflows pass on the exact release candidate.
- [ ] The backend is deployed to a dedicated staging environment and dedicated staging database; do not reuse an existing database until its ownership and schema have been reviewed.
- [ ] For an existing database, back it up, then apply every migration in `backend/README.md` in numeric order (`0002` through `0010`), once each, after a rehearsal on a restored copy. Verify the `device_credentials` table, unique `token_hash`, and `machine_id` foreign key before deploying station-auth code (Issue #19).
- [ ] `JUICED_RATE_LIMIT_HMAC_SECRET` is set to a unique random value of at least 32 characters. Without it, quotes and new rentals return 503.
- [ ] HTTPS is active and the kiosk can reach the configured API without certificate or cleartext-traffic exceptions.
- [ ] A unique station credential is provisioned for this machine; no shared demo token is used, and the payment-device token is never used as a station credential.
- [ ] The APK was built with an explicit `juicedApiEnvironment` and `juicedApiBaseUrl`, and the diagnostic screen shows the intended host.
- [ ] Stripe Terminal test-mode location and Reader M2 registration are confirmed for the test.
- [ ] Actual Stripe fee and venue commission reconciliation is proven against real Stripe test-mode balance transactions, not only mocked tests (Issue #18). Refund and dispute adjustments have a database ledger but no webhook processing yet (Issue #95). Until both are proven, treat venue commission as not reconciled.
- [ ] A sandbox payment succeeds and the backend independently verifies the signed webhook and matching rental, machine, amount, currency, and PaymentIntent.
- [ ] Duplicate webhook delivery and interrupted/retried requests do not create duplicate payments or rentals.
- [ ] The customer kiosk displays only server-provided active rental plans and totals.
- [ ] The owner dashboard can authenticate and show the registered location, machine, pricing, and test rental records.
- [ ] The physical TS58 has been inspected for power, network stability, screen behavior, enclosure condition, and safe placement.
- [ ] Hardware release remains disabled unless and until the separate hardware evidence and physical acceptance gates are completed.

A passing software test is not evidence that the cabinet controller or battery-slot mechanism works.

## 2. Before visiting the venue

Record these values in the operator's secure deployment record (never commit credentials to this repository):

| Item | Required record |
| --- | --- |
| Venue | Approved business name and on-site contact |
| Location | JUICED location ID and venue time zone |
| Machine | Machine ID, public machine code, serial/model, assigned location |
| Software | Backend commit, Android app version, APK SHA-256 |
| API | HTTPS staging/production base URL and health-check result |
| Device identity | Credential identifier and provisioning date; never the token itself |
| Payments | Stripe mode, Terminal Location ID, Reader M2 serial/registration |
| Network | Venue Wi-Fi owner/contact, network name reference, signal test result |
| Support | JUICED operator contact and venue escalation contact |

Do not put bearer tokens, Stripe secret keys, webhook secrets, card data, or customer personal information in screenshots, issue comments, or this file.

## 3. Configure the first location

1. Create the venue/location record in the owner console.
2. Confirm its time zone; timestamps and daily reporting must use the venue's intended local time.
3. Register the machine with a unique public code and assign it to the location.
4. Verify the machine is shown as offline/disabled until its connectivity and device identity have been independently confirmed.
5. Verify the server-side pricing catalog. The currently approved fixed-duration plans are $6 / 30 minutes, $9 / 60 minutes, and $15 / 120 minutes.
6. Do not expose the $30 all-day option until its exact cutoff, expiry, and return policy is defined and implemented. Do not assume that "all day" means 24 hours.
7. Confirm location commission configuration: 15% of the amount remaining after the actual Stripe processing fee. The actual fee must come from the payment result/reconciliation; never hardcode a guessed fee.
8. Confirm the dashboard and kiosk agree on the same machine, location, currency, and active plan catalog.

## 4. Sandbox acceptance test

Run this sequence with Stripe test mode and a designated test rental/customer reference only.

1. Open the kiosk and confirm it identifies the intended station.
2. Load the rental catalog from the backend. Confirm all visible prices and durations match the approved server catalog.
3. Select each enabled plan and verify the displayed amount and duration.
4. Create a rental using the station-bound credential and a fresh idempotency key.
5. Confirm the backend creates an awaiting-payment rental using the server's plan ID and amount; the client must not choose an arbitrary amount.
6. Initialize Stripe Terminal and discover/connect the intended test reader.
7. Collect and process the test payment.
8. Confirm the backend receives the signed webhook and independently verifies test mode, PaymentIntent, rental ID, machine ID, amount, and currency.
9. Refresh the owner dashboard and confirm the same rental and payment state appear.
10. Redeliver the same webhook event in a controlled test and confirm it is treated as an exact duplicate.
11. Retry the same rental request with the same idempotency key and confirm no second rental is created.
12. Test a mismatched amount, currency, machine, rental reference, or event reference in automated tests; each must be rejected without state mutation or device dispatch.
13. Confirm no physical release command is emitted during this acceptance test.

Capture the commit SHA, workflow URLs, test reader identifier, test rental ID, expected/actual amounts, webhook outcome, and screenshots with all secrets and personal data redacted.

## 5. Customer-facing kiosk acceptance

- [ ] Screen is readable at the actual mounting height and venue lighting.
- [ ] Touch targets work reliably across the full display.
- [ ] Rental options, duration, total, and station identity are clear.
- [ ] No stale hardcoded pricing is visible if the server catalog is unavailable.
- [ ] A network/API failure is clearly shown; the kiosk does not pretend a payment or rental succeeded.
- [ ] Payment pending, declined, cancelled, and successful states are distinguishable.
- [ ] A repeated tap or app restart cannot create a second charge.
- [ ] Privacy notice, support contact, return instructions, and rental terms are displayed before public use.
- [ ] Advertising never obscures the payment flow, rental terms, or support instructions.

## 6. Opening-day operating procedure

Before opening:
1. Inspect power, cable strain relief, enclosure stability, screen, ventilation, and physical access.
2. Confirm Wi-Fi connectivity and API health.
3. Confirm the correct machine and location appear in the owner console.
4. Confirm the approved catalog is visible.
5. Confirm Stripe reader battery/charge, pairing, and test-mode/production-mode selection.
6. Confirm support contact and a manual out-of-service sign are available.

During operation:
- Monitor machine connectivity, payment exceptions, pending rentals, and dashboard errors.
- Reconcile provider payment records against JUICED rental records.
- Record any customer report or machine fault as an incident; do not manually mark a payment paid based only on a customer screenshot or kiosk callback.
- Do not attempt cabinet resets, unknown port probing, serial writes, or physical release tests as an operational workaround.

At close:
- Reconcile completed, pending, failed, and refunded payments.
- Review unresolved rentals and support cases.
- Record any machine downtime and inventory discrepancies.
- Preserve relevant logs with secrets and personal data removed.

## 7. Incident and rollback rules

| Symptom | Immediate response |
| --- | --- |
| API unreachable or TLS error | Stop new rentals; verify network, HTTPS certificate, and service health. Do not switch to cleartext HTTP. |
| Reader unavailable | Stop checkout; verify reader registration, charge, Bluetooth, and Stripe Terminal configuration. Do not accept an unverified payment. |
| Payment status uncertain | Do not retry with a new rental/payment blindly. Reconcile the existing PaymentIntent and rental first. |
| Duplicate or mismatched webhook | Keep the rental/payment on hold; preserve event IDs and logs for investigation. |
| Machine/controller fault | Mark the machine out of service. Keep hardware dispatch disabled and contact the supplier/operator. |
| Dashboard or credential issue | Stop administrative changes; rotate/re-provision credentials through the approved secure process. |

Rollback means disabling customer checkout or returning to the last known-good software release. It does not mean enabling the supplier's cloud, bypassing payment verification, using a shared token, or manually issuing a cabinet command.

## 8. Explicitly out of scope until separately verified

- Live Stripe charges, refunds, or production payment credentials during sandbox acceptance.
- Production deployment before staging, database migration, backups, monitoring, and restore procedures are reviewed.
- Battery release/return, serial writes, guessed UART settings, or any cabinet-control command.
- Claims of verified battery telemetry based only on software-side inventory records.
- Public launch until rental terms, customer support, privacy, refunds, and venue responsibilities are approved.

## 9. Sign-off record

| Gate | Evidence / link | Owner | Date | Result |
| --- | --- | --- | --- | --- |
| Release candidate + CI |  |  |  | Pending |
| HTTPS + staging database + schema/migration preflight (Issue #19) |  |  |  | Pending |
| Station credential |  |  |  | Pending |
| Stripe Terminal sandbox |  |  |  | Pending |
| Actual Stripe fee + venue commission reconciliation (Issue #18) |  |  |  | Pending / launch blocker |
| Rental/webhook idempotency |  |  |  | Pending |
| Kiosk + dashboard acceptance |  |  |  | Pending |
| Venue installation inspection |  |  |  | Pending |
| Customer terms + support |  |  |  | Pending |
| Hardware controller verification |  |  |  | Pending / separate gate |

Final decision: **NO-GO** until every required software, payment, venue, and customer-operation gate is evidenced. Hardware release remains disabled independently of this checklist.
