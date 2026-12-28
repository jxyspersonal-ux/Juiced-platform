# JUICED First-Location Operations Runbook

**Status:** Draft — staging/operator preparation only. This document is not authorization to accept live payments, deploy production, or dispense batteries.

## 1. Roles and stop authority

- **Owner / launch lead:** obtains venue approval, confirms the approved backend environment, authorizes any production change, and owns escalation.
- **Station technician:** verifies physical placement, power, Wi-Fi, station identity, and approved software/configuration.
- **Venue operator:** performs opening/closing checks, observes the customer flow, and records incidents.
- **Any operator:** may stop use immediately if payment, rental, station, or battery state is ambiguous. Do not retry actions that could create a second rental or payment until the existing attempt is reconciled.

Record the named person responsible for each role before installation.

## 2. Pre-install checklist

| Check | Owner | Evidence required |
|---|---|---|
| Venue gives written/recorded approval for placement and operating hours | Launch lead | Venue contact and approval record |
| Placement is stable, visible, accessible, and does not obstruct exits or walkways | Venue operator | Installation photo and venue sign-off |
| Power source is approved and safely reachable | Technician | Power-on observation; no damaged cable/outlet |
| Venue Wi-Fi/network access is available and approved | Technician | Successful connection and documented network name (never password) |
| Venue emergency/escalation contact is recorded | Launch lead | Name and contact method in private operator records |
| Station identifier/DID is matched to the physical machine | Technician | Station identity response from the approved backend |
| Correct staging/production host is explicitly confirmed | Launch lead | Host shown in approved configuration and visible environment indicator |
| Customer-facing prices and rental terms are approved and match server configuration | Launch lead | Screenshot/configuration review; unresolved terms listed below |
| Signage and customer support instructions are installed | Venue operator | Photo of installed signage |

Do not write credentials, Wi-Fi passwords, card data, or personal customer data in this runbook or an incident log.

## 3. Environment and credential checks

1. Confirm whether the machine is operating against **staging** or **production** before entering any credential.
2. Read the API host from the approved application configuration and compare it with the launch lead's written environment record. Do not assume two Render services share a database or station identity.
3. Confirm the displayed environment indicator matches the host.
4. Provision a station-bound credential through the approved administrative process. The credential must belong to this station and intended backend environment.
5. Verify the station identity endpoint returns the expected machine identity and station DID.
6. Confirm credentials are stored/handled securely. Never paste tokens into tickets, logs, screenshots, source files, or this runbook.
7. If host, station identity, or credential scope is uncertain, stop. Do not attempt customer checkout.

**Unresolved configuration:** The canonical TS58 staging host and its associated database must be confirmed by the launch lead. A variable named `JUICED_PAYMENT_DEVICE_TOKEN` must not be assumed to be interchangeable with a station-bound device credential without explicit code/configuration verification.

## 4. Reader and payment readiness

- Pair the intended Stripe Terminal reader using the approved Stripe account and Terminal location.
- For pre-launch validation, use test mode and an explicitly approved test procedure only.
- Verify reader discovery, connection, and test-mode payment behavior before considering customer checkout.
- Confirm the backend—not an Android success screen alone—authoritatively records payment state.
- Confirm webhook delivery and reconciliation behavior in the intended environment.
- Do not run a live charge as part of installation or this runbook.

If the reader is unavailable, payment state is pending, or provider/backend state cannot be reconciled, stop checkout and contact the launch lead. Do not ask the customer to tap again until the first attempt is resolved.

## 5. Customer flow observation

Use this section only after the launch lead has authorized the environment and checkout mode.

1. Customer reads the displayed rental prices and terms.
2. Customer selects an available rental option.
3. Kiosk creates or resumes one checkout attempt; repeated taps must not create a second rental.
4. Customer completes the payment flow on the approved reader.
5. Operator verifies the authoritative backend rental/payment state before describing the transaction as complete.
6. If the screen freezes, network drops, or the result is ambiguous, preserve the attempt and escalate. Do not clear app data, generate a new checkout, or initiate another payment merely to make the screen progress.

**Important:** Rental creation is not proof of payment, and payment success is not proof that a battery was physically dispensed. Do not tell a customer that a battery was dispensed unless the station's verified evidence supports that statement.

## 6. Exception handling

| Situation | Operator action | Required escalation/evidence |
|---|---|---|
| Payment declined | Do not initiate a new rental automatically. Follow the approved retry/refusal policy after confirming no successful payment exists. | Payment state/reference from backend; launch lead |
| Reader unavailable | Pause checkout; do not collect payment by an unapproved method. | Reader status and time; technician |
| Payment pending or ambiguous | Do not retry or create another rental. Preserve the active attempt. | Rental ID and backend state; launch lead |
| Network drops | Stop new checkout attempts until connectivity and existing attempt state are reconciled. | Time, station ID, displayed error |
| Station offline | Pause rentals; do not bypass station authentication or environment checks. | Station status and last known healthy check |
| Battery not returned | Record the rental and battery identifiers if available; follow the approved customer-support and venue escalation process. Do not remotely trigger hardware actions. | Rental reference, time, operator |
| Refund request | Record the request and route it to the authorized payment administrator. Do not promise a refund until provider state confirms it. | Payment reference and request details |
| Unexpected dispense/return indication | Stop station use and preserve evidence. Do not send another command. | Station event, time, rental reference; technician and launch lead |

Do not record full payment-card numbers, security codes, passwords, API tokens, or unnecessary customer personal information.

## 7. Daily opening checklist

- Confirm the venue is open and the station is physically secure.
- Confirm power and network connectivity.
- Confirm the kiosk shows the approved environment and expected station identity.
- Confirm the reader is available if checkout is authorized.
- Confirm displayed prices/terms match the approved configuration.
- Review unresolved incidents and pending payment/rental attempts before allowing new checkout.
- Confirm the venue contact and escalation path are available.

Record operator, date/time, station ID, environment, and pass/fail for each check.

## 8. Daily closing checklist

- Stop new rentals according to venue operating hours.
- Review unresolved/pending rentals, payments, refunds, and battery-return exceptions.
- Reconcile operator observations with backend records; do not infer completion from the kiosk screen alone.
- Record station/network/reader faults and escalate unresolved discrepancies.
- Leave the station in the venue-approved physical state. Do not open the cabinet or alter wiring.

## 9. Incident log fields

Use a restricted operational system; this template is not a place to store secrets or card data.

- Date/time and time zone
- Venue and station ID/DID
- Environment and API host (host only; no tokens)
- Operator name/role
- Incident category and concise factual description
- Rental ID and provider reference, if applicable (no payment-card data)
- Exact displayed error/status
- Network and reader observations
- Actions taken and who authorized them
- Current known state: unresolved / pending / reconciled / escalated
- Escalation contact and follow-up owner
- Evidence link stored in the approved restricted location

## 10. Go / no-go gate

**GO for a limited, explicitly authorized test only when all applicable evidence is present:**
- Venue approval and safe placement are documented.
- Environment and backend host are confirmed and visibly identified.
- Station identity and station-bound credential are verified against that environment.
- Reader pairing and test-mode payment/reconciliation are verified.
- Customer pricing and terms are approved and match the configured catalog.
- Duplicate-tap, timeout, restart, and pending-payment recovery checks pass.
- Operators know how to stop checkout and escalate ambiguous states.

**NO-GO for production customer checkout or physical dispensing while any of these remain unresolved:**
- Canonical backend host/database or station credential mapping is uncertain.
- Checkout idempotency or pending-checkout recovery is not verified.
- Stripe webhook/payment reconciliation is not verified.
- Actual Stripe fee/venue commission reporting is not reconciled where required by the venue agreement.
- Physical TS58 dispense/return protocol and acknowledgements are not verified on the actual machine.
- Hardware release remains disabled or its authorization gate has not been formally approved.
- Production security, monitoring, backup/restore, and operational ownership are incomplete.

A successful software build, emulator test, simulated reader test, or staging payment does **not** by itself satisfy the physical hardware or production go-live gates.

## 11. Known unresolved launch items

Update this list only when supported by test evidence and an accountable reviewer:

- Confirm canonical staging host and database; keep staging and production identities separate.
- Verify station-bound credential provisioning and identity response on the intended host.
- Complete durable Android/backend checkout idempotency and pending-payment recovery tests.
- Verify Stripe Terminal reader pairing and webhook reconciliation in test mode.
- Confirm the approved meaning/duration of “all day” before representing it as a precise rental duration.
- Verify actual Stripe fee retrieval and venue commission reconciliation.
- Obtain supplier-approved TS58 protocol evidence and perform a separately authorized read-only hardware validation.
- Verify physical dispense and return behavior only under a separately approved, controlled test plan.
- Complete production security, monitoring, backup/restore, and incident ownership review.

**This runbook records operational controls; it does not certify that any unresolved item is complete.**
