# JUICED First-Location Operations Runbook

**Status:** Draft — operational template, not authorization to launch  
**Applies to:** First JUICED TS58 kiosk location  
**Safety default:** Hardware release remains disabled; no live payment or production operation is authorized by this document.

This runbook is deliberately evidence-based. A checkbox is complete only when the named person records the observable evidence. Do not infer that a feature works because a screen or API endpoint exists.

## 1. Roles

- **JUICED owner/operator:** approves venue, environment, pricing, credentials, payment configuration, and go/no-go decision.
- **Venue contact:** confirms placement, power, Wi-Fi access, opening hours, and incident contact.
- **Technical operator:** verifies the approved build, backend identity, reader pairing, logs, and recovery behavior.
- **Customer-facing staff:** explains the rental process and routes payment or equipment issues to the operator.

One person may fill multiple roles, but the person and completion evidence must be recorded.

## 2. Before installation

- [ ] Venue permission and placement approved. Evidence: venue contact, approval date, and agreed placement.
- [ ] Power outlet and cable route checked; no trip, water, heat, or obstruction hazard. Evidence: operator inspection.
- [ ] Wi-Fi/network owner and support contact recorded. Evidence: successful connectivity check from the kiosk.
- [ ] Kiosk is physically secure, visible, accessible, and does not obstruct exits or customer flow. Evidence: operator inspection/photo retained outside this repository.
- [ ] Customer-facing price display and support contact are prepared. Evidence: approved signage proof.
- [ ] Venue commission and settlement/reporting expectations are documented in the venue agreement. Evidence: signed agreement or owner approval.
- [ ] A named person is responsible for opening checks, closing checks, and incident escalation.

## 3. Build and environment verification

- [ ] Record the exact APK version, version code, source commit SHA, artifact URL, SHA-256, and signing-certificate fingerprint.
- [ ] Confirm whether the installed app is a diagnostic/debug build, staging build, or signed production build. A debug APK is not a production release.
- [ ] Confirm the kiosk visibly identifies its environment and selected API host without displaying credentials.
- [ ] Owner confirms the canonical backend service and database for this station. Do not assume credentials or rental records carry across separate Render services.
- [ ] Confirm station identity using the authenticated identity endpoint and compare the returned machine/station identity with the operator's provisioning record.
- [ ] Confirm the station-bound device credential was provisioned for this exact service and station. Store it only in the approved secret store/device configuration; never paste it into this runbook, logs, tickets, or chat.
- [ ] Confirm database migration/preflight checks against the intended database before enabling any dependent API behavior.
- [ ] Confirm production and staging secrets, webhook signing secrets, Terminal location IDs, and admin credentials are distinct and correctly scoped.

**Stop:** If the API host, station identity, credential scope, database schema, or app environment is uncertain, do not proceed to customer checkout.

## 4. Payment-terminal validation

- [ ] Confirm the Stripe account mode and intended Terminal location with the owner.
- [ ] Pair the approved reader to the kiosk using the documented app flow.
- [ ] Record reader model, serial/identifier (if appropriate), firmware/software version, and pairing result; do not record card data.
- [ ] Complete the approved sandbox/simulated-reader test flow first.
- [ ] Verify the backend, not merely the Android screen, records the authoritative payment result and associates it with exactly one rental.
- [ ] Verify duplicate webhook delivery and interrupted/retried requests do not create duplicate payment or rental records.
- [ ] Confirm failed, cancelled, and pending payments remain visibly distinct from successful payments.
- [ ] Confirm refund and dispute handling is documented before accepting production payments.

**Stop:** A client-side success message alone is not proof of a completed payment. Do not use a live card or live-mode key during staging validation.

## 5. Customer-flow acceptance (sandbox only until separately authorized)

For each test, record the test timestamp, app version, backend environment, test rental reference, and observed backend result. Do not record card numbers or secrets.

- [ ] Customer can view the approved plans and exact prices: $6 / 30 minutes, $9 / 1 hour, $15 / 2 hours, and $30 / all day.
- [ ] The all-day duration/expiry behavior is explicitly approved and implemented before that plan is offered; do not infer a duration from the label.
- [ ] Rapid repeated taps and a lost network response do not create multiple rentals.
- [ ] An app restart during a pending checkout restores the existing checkout instead of creating a new rental.
- [ ] Payment pending, payment failed, payment succeeded, and rental active states are distinguishable.
- [ ] A successful payment is not treated as proof that a battery was physically dispensed.
- [ ] Return behavior is not advertised as operational until the actual station return event and its correlation to the rental have been verified on the physical unit.

## 6. Exception handling

| Situation | Immediate operator action | Do not do |
|---|---|---|
| Reader unavailable | Stop new checkout attempts; record time and reader status; contact technical operator. | Do not repeatedly create rentals or switch to a live/manual charge workaround. |
| Payment pending or result unclear | Keep the same checkout/rental reference; check authoritative backend/payment state. | Do not create a fresh rental or charge again to “see if it works.” |
| Payment declined/cancelled | Confirm backend state; explain that no successful payment is recorded; follow the approved retry policy. | Do not mark the rental paid based on the kiosk screen alone. |
| Kiosk/backend offline | Pause rentals; record outage start and visible error; notify owner/technical operator. | Do not bypass station authentication or point the kiosk at an unapproved backend. |
| Battery not returned or dispense uncertain | Record rental reference and physical observation; escalate to owner. | Do not send manual serial commands or claim a dispense/return event without evidence. |
| Refund request | Capture the rental/payment reference and route to the authorized owner/operator. | Do not promise a refund or issue one outside the approved payment workflow. |
| Suspected duplicate rental/payment | Stop further attempts for that checkout; preserve timestamps and references; escalate for reconciliation. | Do not delete records or retry with a new idempotency key while the outcome is ambiguous. |

## 7. Daily opening and closing checks

**Opening**
- [ ] Inspect cabinet, screen, power, cables, and placement.
- [ ] Confirm network connectivity and approved environment indicator.
- [ ] Confirm backend station identity and station status.
- [ ] Confirm reader availability using the approved non-live check.
- [ ] Confirm prices and customer support contact are visible.
- [ ] Confirm no unresolved payment/rental incident is being carried forward.

**Closing**
- [ ] Stop new rentals using the approved operator procedure, if available.
- [ ] Reconcile rental/payment exceptions with authoritative backend records.
- [ ] Record station/network/reader issues and any equipment discrepancy.
- [ ] Notify the owner of unresolved cases; do not erase or manually alter transaction records.

## 8. Incident log template

Record only operational references; never include secrets or payment-card data.

- Date/time and timezone:
- Venue and station identifier:
- Reporter and callback contact:
- App version/build commit:
- Backend environment/host label (no tokens):
- Reader status:
- Rental reference / payment reference:
- Customer-visible symptom:
- Observed backend state:
- Steps already taken:
- Whether checkout was paused:
- Escalation owner and time:
- Resolution and evidence:

## 9. Go/no-go authorization

The owner must mark each gate **PASS** with evidence before production use. Any **FAIL**, **UNKNOWN**, or missing evidence means **NO-GO**.

- [ ] Signed/reproducible production APK and artifact provenance verified on the actual Android 10 / ARMv7 TS58.
- [ ] Approved production API host, database, station identity, and station-bound credential verified.
- [ ] Required database migrations and schema preflight verified on the intended database.
- [ ] Payment Terminal reader compatibility and backend-authoritative payment reconciliation verified.
- [ ] Rental creation and payment recovery are idempotent across retries and app restarts.
- [ ] Refund, dispute, and support escalation procedures approved.
- [ ] Venue placement, power, network, signage, and operator responsibilities accepted.
- [ ] Physical TS58 dispense/return behavior independently verified with supplier-approved protocol evidence and controlled hardware tests.
- [ ] Hardware safety gates reviewed and explicitly authorized by the owner; no implicit enablement.
- [ ] Backup, monitoring, incident response, and rollback procedures reviewed.

**Important:** This checklist does not itself enable production, live charges, or hardware dispatch. Physical release must remain disabled until the separate hardware verification and authorization process is complete.

## 10. Launch decision record

- Decision: NO-GO / GO (owner selects one)
- Approved environment:
- Approved APK version and SHA-256:
- Approved backend service:
- Station identity:
- Evidence links:
- Open exceptions accepted by owner:
- Owner name/sign-off:
- Date/time:
