# Supplier APK reverse-engineering and JUICED replacement plan

**Reference package:** `ChargerPos.BS.T.26.09.1.apk` (user-supplied)
**Package build revision:** `c4770ab00c031491b4747176d1c57abf7ba562c7`
**Android Gradle Plugin metadata:** 8.6.1
**Target project:** JUICED Platform
**Status:** Static inventory completed; behavioral and protocol analysis pending.

## Objective

Build an independently maintained JUICED Android kiosk application and backend that reproduce the required business workflows without depending on the supplier's application or proprietary backend. This document records observed package facts separately from hypotheses. It is not a claim that supplier source code has been recovered.

## Package facts observed

The supplied APK contains five DEX files, Android native libraries for multiple ABIs, including `libserial_port.so`, Stripe Terminal/offline-mode assets, and embedded Gradle version-control metadata.

Strings and class-name inventory expose the following references:

- Supplier host: `www.coolinktech.com`
- HTTP paths: `/getbase.php`, `/getadvs.php`, `/getapk.php`, `/error.php`
- MQTT client library: Eclipse Paho MQTT
- Serial implementation class names: `TaskSeries1`, `TaskSeries1$SerialControl`, `SerialPort`
- Serial device strings include `/dev/ttyS1`, `/dev/ttyS7`, `/dev/ttyHS2`, and `/dev/ttyBBposUart`
- A string references opening `/dev/ttyS1` at 115200 baud.
- Payment-related class names include `CreatePaymentIntentRequestExt`, `PaymentIntentCreationResponse`, `RentByPosFragment`, and `RentPosProcessFragment`.

These are static package observations only. They do not prove endpoint schemas, current server availability, which serial port controls the battery controller, or the framing/meaning of any hardware command.

## Runtime failures reported by operator

- UI reports no rentable power banks although batteries are physically inserted.
- UI displays `charging_rulesFailed`.
- UI displays `create_paymentIntentFailed`.
- A recorded payment terminal has processed payments previously.
- Wi-Fi is connected.
- Advertisements have appeared on the kiosk.

These observations do not yet establish a single root cause. Inventory, charging rules, and payment-intent creation may fail independently.

## Existing JUICED implementation to extend

The canonical repository already contains:
- Android kiosk/payment app under `android-kiosk/`
- HTTPS-only JUICED API client and Stripe Terminal integration
- Backend under `backend/`
- Rental lifecycle and pricing modules
- A fail-closed hardware adapter with physical dispatch disabled
- Campaigns, campaign targets, and ad-event storage in the backend

Do not create duplicate Android or backend subsystems. Extend the existing architecture after reconciling active PRs and dependencies.

## Replacement scope

### Android kiosk
1. JUICED-branded home screen and rental selection.
2. Machine configuration and health status.
3. Rental quote display sourced from JUICED backend.
4. Stripe Terminal payment flow using server-created PaymentIntents.
5. Rental confirmation and customer return guidance.
6. Offline/error states that explain the exact failing subsystem.
7. Advertising playback with server-assigned campaign playlists.
8. Secure per-machine configuration; no embedded secrets.

### Backend
1. Machine registration and station-bound authentication.
2. Machine health and inventory snapshots.
3. Versioned pricing/charging-rule API.
4. Quote, rental, payment-intent, webhook, and return lifecycle.
5. Campaign upload/approval/targeting/scheduling.
6. Ad playback manifest and impression/click events.
7. Audit logs and structured error correlation.

### Hardware integration
1. Preserve the existing hardware adapter boundary.
2. Identify the TS58 controller port from approved evidence.
3. Obtain supplier documentation or capture read-only responses with explicit authorization.
4. Document framing, checksum, byte order, acknowledgements, timeouts, and recovery from evidence.
5. Keep all serial writes and physical release operations disabled until separately reviewed and approved.

## Required investigation to resolve supplier failures

- Capture sanitized device logs around `charging_rulesFailed` and `create_paymentIntentFailed`.
- Record HTTP method, path, status code, response body, correlation ID, and timestamp for the relevant requests; redact tokens, card data, and personal data.
- Obtain the machine's supplier device ID and configuration state from its authorized administrator interface.
- Determine whether `getbase.php` and `getadvs.php` are still active and document their request/response schemas only from authorized runtime observations or supplier documentation.
- Trace the inventory UI to the supplier response field that determines rentable slot count.
- Trace the payment error to the exact server/Stripe response rather than infer from the UI message.
- Do not probe undocumented supplier services, bypass authentication, extract credentials, or replay payment requests.

## Acceptance criteria for JUICED replacement

- Android 10 / TS58-compatible APK builds in CI for the device's verified ABI.
- Rental price and duration shown correctly from backend pricing rules.
- Inventory UI distinguishes occupied, available, unavailable, and unknown states.
- PaymentIntent creation errors are surfaced with safe, actionable diagnostic IDs.
- Stripe test-mode payment and webhook reconciliation pass.
- Campaign playlists target only selected machine IDs.
- Ad impressions are recorded with machine/campaign identifiers.
- All tests pass on the exact PR head.
- No live payment, production deployment, serial write, or battery release during this workstream.

## Safety and ownership boundary

Use the supplier APK as a behavioral and compatibility reference, not as a source-code or credential donor. Reimplement required behavior in original JUICED code. Do not copy supplier proprietary source, secrets, signing keys, customer data, or private backend assets. Continue to use the existing canonical progress file as the sole completion record.
