# JUICED — Project Handoff & Recovery Backup
**Snapshot date:** 2026-12-26  
**Purpose:** Preserve project intent, confirmed facts, architecture, implementation status, safety constraints, unresolved questions, and next actions so work can resume accurately in a new conversation or workspace.

> This is a handoff snapshot, not a claim that the system is production-ready. Distinguish **implemented**, **CI-verified**, **reported in prior work**, and **not yet verified on physical hardware**. Never infer physical dispense from a successful API response or payment.

## 1. Product goal and non-negotiable direction

JUICED is an independent, multi-location smart power-bank rental platform. It uses the supplier's TS-series kiosk hardware as the physical cabinet, but JUICED must own and control the customer experience and business logic:

- JUICED-owned Android kiosk app and UI.
- JUICED-owned backend, database, rental lifecycle, battery inventory model, and device-control layer.
- JUICED-owned Stripe Terminal payment integration and payment reconciliation.
- JUICED-owned operator dashboard, location/machine management, reporting, and future advertising/content.
- No long-term dependency on supplier TERMS account, Coolink cloud, Coolink app, supplier support, or supplier-hosted rental/payment logic.

The supplier's documentation and APIs are useful evidence about the hardware, but they must not become a required cloud dependency. A temporary adapter may be useful for controlled migration/testing; the target architecture is direct local control of the kiosk/controller plus JUICED backend services.

The user explicitly wants independent ownership of the software and ability to run the machines without supplier support. Do not reset, delete, unlink, or otherwise disturb the existing supplier registrations while migration/testing is underway.

## 2. Business and product context

- Brand: **JUICED**.
- Initial hardware purchase: two rental machines, two stands, and five extra batteries for **$1,320**.
- Initial deployment: one machine placed in a break-room location; second location was not yet secured in prior discussions.
- The user also purchased two Square readers, but the active kiosk payment direction in the current engineering work is **Stripe Terminal / Stripe Reader M2**.
- Stripe M2 is associated with the user's Stripe account. Physical pairing and successful card-present test on the TS58 are not yet verified.
- Prior proposed rental pricing included **$6 / 30 minutes, $9 / 1 hour, $15 / 2 hours, $30 / all day**, and an alternative idea of $2 per 15 minutes. These are historical proposals, not confirmed live pricing.
- Business-location economics previously discussed: 15% commission to host businesses after Stripe fees; JUICED pays Stripe processing fees. Confirm current commercial terms before implementing payout logic.
- Visual identity: electric/bright green charger theme; user prefers a clean, clear look with less background. Ads should be configurable per machine/location, including a break-room screen/ad with a location-specific photo and pricing.
- Longer-term product ambition: a Ziosk-like kiosk experience adapted to charging—advertisements and potentially other customer-facing content/services. This is a future product direction, not a prerequisite for the core rental/payment release.

## 3. Known physical hardware

### TS58 kiosk
Latest user-provided Settings screenshot confirms:
- Android **10**.
- Build fingerprint/build label shown: `ceres_c4-eng`.
- Kernel: **4.9.170**.
- Android security patch: **November 5, 2020**.
- The prior setup instructions identified Android 10 as compatible with the JUICED app target environment.
- Current physical setup step in the latest screenshot: connect TS58 to Wi-Fi from Settings → Network & Internet / Wi-Fi and verify it says Connected.
- User was explicitly told not to factory-reset the machine or change developer settings during this step.

Previously inspected device/hardware facts:
- SoC: Allwinner A133.
- Android 10 / API 29.
- RAM: 2 GB.
- Storage: 16 GB.
- Display: 1280 × 800.
- ABI: 32-bit ARM; verify `armeabi-v7a` in every final APK and all native dependencies.
- Wi-Fi available.
- The machine's Android hardware serial was recorded as `4c000c4c0806487235e`.
- Machine label: TS58.
- A second registered machine TS57 exists, but its Android hardware serial was not identified in the prior record.
- Existing Coolink Operation Platform access showed TS57 and TS58 registered. Preserve these records; do not reset/delete/unlink them.

### Original kiosk software
- Original supplier APK archive: `ChargerPos.BS.T.26.09.1.apk.zip`.
- Original package: `com.mini.chargerPos`.
- APK analysis found Stripe Terminal, Bluetooth, serial-port libraries, MQTT, offline-payment components, and rental/return functionality across five DEX files.
- This is a compiled APK, not the original source project. Treat reverse-engineered behavior as evidence, not a complete protocol specification.

### Serial-port uncertainty — do not guess
Different investigations recorded different candidate serial ports:
- Earlier original-app inspection reported `/dev/ttyS7` at **115200 baud**.
- A later `TaskSeries1` / `SerialControl` investigation referenced `/dev/ttyS1`, `sendTxt()`, a callback, CRC16, and brace-delimited `@` framing.
- Candidate command tokens observed in fragments: `CN`, `CM`, `CQ`, `EQ`, `CS`.
- The exact port role, framing, CRC coverage, command semantics, response/acknowledgement rules, and release command are **not confirmed**.
- Keep serial writes and all physical battery-release commands disabled until the exact port/protocol is verified on the TS58. Do not try candidate release commands experimentally.

## 4. Software architecture and current repository

GitHub repository:
- **Repository:** `jxyspersonal-ux/Juiced-platform`
- **URL:** https://github.com/jxyspersonal-ux/Juiced-platform
- Default branch: `main`.
- Development branch: `work/ts58-independent-hardware-probe`.
- This handoff snapshot branch: `backup/2026-12-26-juiced-project-handoff`.
- Latest relevant commit observed during this backup: `9daeebc18b62ba33a75ebb201a206a22254cc704` — “Correct JUICED payment API callback Kotlin syntax”.
- The repository README describes JUICED as a power-bank rental platform with smart kiosks, Stripe Terminal, device management, rental tracking, and centralized dashboard.

Important: the default `main` branch had older initial documentation/status when inspected. The active development work and fuller project status were on `work/ts58-independent-hardware-probe`. Always inspect the active branch and its latest commit before continuing; do not assume `main` contains the newest implementation.

### Backend (development branch)
Reported implementation:
- Python **FastAPI**.
- SQLAlchemy persistence.
- PostgreSQL deployment via Docker Compose; SQLite for local testing.
- Admin and kiosk/device authentication.
- Persistent records for machines, rentals, device events, and Stripe webhook event IDs.
- Stripe Terminal connection-token endpoint.
- Server-created card-present PaymentIntents.
- Signature-verified Stripe webhook processing.
- Authenticated rental-status endpoint polled by kiosk.
- Owner dashboard MVP: machine registration, rental creation, revenue/activity views, station query, and guarded dispense requests.
- Vendor/device callback parsing for JSON, form-encoded, and raw semicolon-separated key:value payloads.
- Durable station-command outbox and separate worker; command-row locking, one-shot attempts, and a 12-second per-station interval in the vendor adapter.
- Database migration files were reported through migrations 0002–0004 in one status snapshot; a later development report also referenced migration `0005_battery_inventory.sql`. Inspect the active branch's migrations before running or changing schema.
- Recent prior work reported callback reconciliation and battery inventory model hardening.

### Android kiosk app (development branch)
Reported implementation:
- Kotlin Android app under `android-kiosk/`.
- Android Gradle build.
- Stripe Terminal SDK **6.2.0**.
- Android SDK/API target **35** in the development build configuration; actual TS58 runtime is Android 10/API 29, so maintain runtime compatibility.
- Kotlin **2.3.21**.
- Android Gradle Plugin **8.13.2**.
- Gradle 8.
- CI verifies the TS58 `armeabi-v7a` ABI/dependencies.
- Separate simulated-reader discovery and physical Bluetooth Reader M2 discovery were added.
- HTTPS-only JUICED API client at `android-kiosk/app/src/main/java/com/juiced/payments/net/JuicedApi.kt`.
- API client requires an HTTPS base URL and a nonblank runtime device token; uses Bearer auth, JSON, background executor, and main-thread callbacks.
- Methods include connection token, create payment intent, and get rental status.
- Latest known commit corrected malformed Kotlin callback syntax in `createPaymentIntent`.

### Stripe/payment flow
Intended flow:
1. Kiosk creates/starts a JUICED rental.
2. Backend creates/reuses a PaymentIntent for that rental.
3. Kiosk obtains a Stripe Terminal connection token from JUICED backend.
4. Stripe Terminal reader collects card-present payment.
5. Stripe webhook signature is verified by backend.
6. Backend marks payment successful only from the verified webhook.
7. Backend/device-control layer requests a battery dispense only when its safety gates are explicitly enabled.
8. A separate, correlated physical station confirmation is required before rental becomes ACTIVE and timer starts.
9. Kiosk polls rental status and displays ACTIVE only after backend confirms payment plus dispense.

Rules:
- Never treat a kiosk callback alone as authoritative payment success.
- Never release a battery solely because a PaymentIntent succeeded.
- Never start rental timer until physical dispense confirmation is received and correlated to the correct machine/order/battery.
- Payment retries must be idempotent. Prior work reported reuse of an existing PaymentIntent with amount/currency/status checks and duplicate-payment protection.
- Sandbox end-to-end requires configured Stripe test secret, webhook signing secret, and Terminal Location.
- Never place Stripe secret keys, webhook secrets, vendor secrets, device credentials, or signing keys in APK/source control/client-side dashboard.

### Backend API paths observed in Android client
- `POST /api/v1/terminal/connection-token`
- `POST /api/v1/rentals/{rentalId}/payment-intent`
- `GET /api/v1/rentals/{rentalId}`

The API client expects an HTTPS base URL and a per-device Bearer token supplied at runtime. Confirm server route schemas and response fields from current backend code before changing Android integration.

## 5. Supplier TERMS/Coolink API — reference only, not target dependency

The uploaded supplier document was titled **Mini Device Operational Control API Interface Document**. It describes:
- A Power Bank Rental System calling TERMS, which forwards commands to a station.
- API request mode POST; response type JSON.
- Common parameters: `AppID`, `SecretKey`, and `did`.
- Account-specific base URL is provisioned after account creation.
- URL pattern recorded in the implementation notes:
  `{ACCOUNT_BASE_URL}/index.php?mod=controllers&act=mini_api_v2&opt={operation}`
- Device events are forwarded to a configured Token URL; the receiving system must respond with the literal plain-text string `success`.
- `DIDINFO` is the stable station identifier. Do not rely on hardware-version-dependent `STATIONID`.

Operations described:
- `query_confirm`: query battery/slot data.
- `sync_battery`: synchronize inventory/telemetry.
- `popup_confirm_with_cable`: rent battery by cable type.
- Other supplier operations include `slot_lock`, `slot_unlock`, `popup_confirm`, `reboot`, and `lockmode`; manual unlock/pop-up/reboot operations are not part of customer rental flow and must not be exposed casually.

Cable values recorded:
- 1 = Lightning.
- 2 = Micro-USB + Lightning.
- 3 = Type-C + Micro-USB + Lightning.
- Supplier document says cable-rental calls must be more than 11 seconds apart; the adapter uses a 12-second per-machine interval.

Important response semantics:
- `code=0` means command accepted/forwarded, **not** proof of physical dispense.
- `rent_confirm` with `STATUS=1` means battery successfully taken.
- `STATUS=0` means communication success only, not proof of dispense.
- `STATUS=3, 7, 8, 30, 31, 32` are exception states and must not activate a rental.
- `return_back` indicates successful return; `return_key` indicates unsuccessful return.
- Heartbeat/login messages update connectivity.
- Correlate callbacks using `DIDINFO + ORDERID`; correlate return using DIDINFO and battery ID.

Unresolved supplier-interface issues:
- Account-specific HTTPS base URL and credentials were not available in the inspected project record.
- The document does not clearly define POST body encoding; code currently uses POST form fields, but live dispatch remains blocked pending supplier confirmation.
- Callback authentication is not specified in the document. A shared callback bearer token was proposed; supplier must confirm support or agree on an alternative authenticated/allowlisted mechanism.
- Exact TS58 firmware behavior, callback fields, timeout/duplicate-order behavior, and battery IDs on rent/return events need confirmation.
- This integration is a migration/testing bridge only if necessary. The long-term target is independent local controller access.

## 6. Hardware protocol research and safe investigation plan

Reverse engineering has recovered fragments but not a verified protocol. Prior work referenced:
- `TaskSeries1` and `SerialControl`.
- Candidate port `/dev/ttyS1` in one path; conflicting `/dev/ttyS7` in original APK inspection.
- `sendTxt()` and callback-based response handling.
- CRC16.
- Brace-delimited frames with an `@` marker.
- Candidate command tokens `CN`, `CM`, `CQ`, `EQ`, `CS`.

Next safe research sequence:
1. Inspect the original APK's serial classes and call sites again; record exact class/method names and all port/baud references.
2. Inspect the current TS58 device read-only: available serial devices, permissions, process ownership, kernel/device-tree clues, and logs.
3. Determine which candidate port maps to the actual cabinet controller. Do not write to either port yet.
4. Recover complete frame grammar, length/escaping, CRC16 polynomial/initialization/byte order/coverage, request IDs, acknowledgements, timeouts, and status/error meanings from code.
5. Build a read-only probe and unit tests using captured frames/fixtures.
6. Compare read-only inventory/status results against the physical cabinet.
7. Only after protocol is independently verified, design a gated release/return adapter with explicit acknowledgements, idempotency, audit logs, fault states, and emergency disable.
8. Keep physical release disabled until a controlled test plan and rollback/safety procedure exist.

## 7. Current validation snapshot (2026-12-26)

Evidence from the development work:
- Backend/database and Docker Compose were reported passing.
- One recent report said **65 backend tests passed**.
- A branch status document recorded **23 tests passed** at an earlier checkpoint and stated newer auto-dispatch/idempotency changes were awaiting CI. Treat these as different snapshots; inspect current CI logs for the definitive count.
- Android compilation and TS58 `armeabi-v7a` dependency checks were reported passing in multiple CI runs.
- The GitHub Actions run associated with commit `9daeebc18b62ba33a75ebb201a206a22254cc704` was observed as **Android kiosk build: completed / success** (run number 12).
- Earlier emulator smoke test failed because hosted runner did not expose `emulator-5554`; a later retry was configured to use a headless API 29 emulator and preserve the APK artifact even if smoke testing fails.
- The most recent project context still listed emulator smoke-test success as unresolved. Do not claim emulator or on-device success solely from the Android build workflow passing.
- A previously retrieved APK predates the physical Reader M2 discovery button and is not necessarily the latest build. Retrieve the artifact from the latest successful workflow and record its commit, checksum, and ABI before installing.
- Physical TS58 install, M2 pairing/card-present payment, actual cabinet release, return behavior, and fault handling remain unverified.

## 8. Production and security gates

Do not claim production readiness or enable live payment/dispense until all applicable gates pass:
- Android APK installs and runs on actual TS58 Android 10/API 29.
- All native dependencies support `armeabi-v7a`.
- Emulator smoke test passes or limitations are documented; physical TS58 test passes.
- Stripe Terminal M2 pairs and completes a Stripe test-mode card-present payment on the TS58.
- Webhook signature verification and duplicate/retry handling pass.
- Backend persists and reconciles payment, device event, battery inventory, and rental state.
- Physical controller protocol is verified and actual release/return acknowledgement is tested.
- Faults, timeouts, duplicate commands, mismatched callbacks, lost connectivity, and recovery are tested.
- Vendor API live dispatch remains disabled unless deliberately used and all credentials/encoding/callback controls are verified.
- Production admin security is stronger than the current shared bearer-token MVP: individual identity, MFA, roles, audit trail.
- HTTPS hosting, secrets management, database migrations, backups/restores, monitoring, alerting, and incident/recovery drills are in place.

## 9. Immediate physical-device task

The latest screenshot shows the TS58 on Android 10 Settings. The immediate user-side task is:
1. Return to main Settings.
2. Open Network & Internet / Wi-Fi.
3. Connect TS58 to the intended Wi-Fi network.
4. Verify the status says Connected.
5. Send a photo of the connected state.

Do not factory-reset the machine, change developer settings, remove supplier registrations, or attempt release commands during this setup.

## 10. Next engineering actions — ordered

1. **Capture current GitHub state:** active branch, latest commit, workflow run IDs, job logs, artifact name, and APK checksum.
2. **Preserve APK artifact:** download the latest successful Android build, confirm it is the build after the physical-reader UI changes, inspect package/version/ABI, and retain a copy.
3. **Complete Android validation:** run emulator smoke test; then install on TS58 once Wi-Fi is confirmed.
4. **Verify API configuration safely:** set JUICED HTTPS backend URL and device credential at runtime; do not hard-code secrets.
5. **Stripe sandbox:** configure test secret, webhook signing secret, Terminal Location, and test device token; test a simulated/payment-reader flow without enabling physical release.
6. **Reconcile latest backend tests:** inspect current workflow results and resolve any pending auto-dispatch/idempotency regression results.
7. **Finish serial reverse engineering:** resolve `/dev/ttyS1` vs `/dev/ttyS7`, framing, CRC16, and read-only status command.
8. **Build independent local hardware driver:** do not depend on supplier cloud for routine rental/dispense.
9. **Connect verified hardware events to backend:** correlate machine, rental, battery, payment, dispense, and return events.
10. **Harden dashboard and deployment:** operator roles, audit trail, device health, battery inventory, revenue/rental reports, secrets, HTTPS, backups, monitoring.
11. **Run controlled physical test plan:** only after all read-only and payment gates pass; keep a physical emergency-disable path.

## 11. Facts still missing / must not be invented

- Exact deployment host/domain, backend base URL, production database URL, and environment configuration.
- Actual GitHub workflow artifact URL/name and APK checksum.
- Definitive current backend test count and full CI result for every latest commit.
- Emulator smoke-test final result.
- TS58 Wi-Fi connected confirmation.
- Stripe Terminal Location ID and sandbox secret/webhook configuration (do not request secrets in chat; configure securely).
- M2 pairing and payment test result on the TS58.
- Confirmed serial port, baud, controller mapping, complete wire protocol, and safe release/return commands.
- TS57 Android hardware serial.
- Supplier account-specific TERMS base URL/AppID/SecretKey and callback authentication details; do not make these prerequisites for the independent target.
- Final commercial pricing, host commission contract, tax treatment, and customer terms.

## 12. Operating instructions for future project sessions

- Start by reading this handoff and inspecting the active GitHub branch, latest commit, workflows, and repository files. This document is a snapshot and can become stale.
- Preserve the user's hard requirement: JUICED must become independent of supplier TERMS/Coolink cloud/app/support.
- Do not tell the user a task is complete unless a tool or physical test confirms it.
- Do not silently guess ports, commands, URLs, credentials, Stripe configuration, or device behavior.
- Never expose secrets or put them in source control, APKs, screenshots, or chat.
- Make reversible changes, commit coherent work, retain build artifacts, and update this handoff whenever architecture, test results, or blockers change.
- Keep battery release disabled until protocol verification and physical testing are complete.


## 13. Follow-up update after handoff backup

- User reports the TS58 is now connected to Wi-Fi. A photo showing the Connected state has not yet been reviewed; treat Wi-Fi as user-reported, not independently verified.
- Reviewed latest main-branch Android CI run 18 (`e47d6cb9bcc0bfae94faf14d257ed929432bb7b2`): ABI verification and debug APK compilation passed; emulator smoke test failed because ADB repeatedly reported `emulator-5554` not found / connection refused and timed out. The upload step was skipped because it did not run after the failed smoke test.
- The earlier successful Android CI run 12 (commit `9daeebc18b62ba33a75ebb201a206a22254cc704`) produced artifact `juiced-android-kiosk-debug` (artifact ID `17921834919`, SHA-256 `cf7876f6df519d8611b46d14772c762a1779f63df78fcdfd2dd3aa32fed6c285`). This artifact is an earlier build and was not confirmed to include the latest physical Reader M2 UI; do not install it as the final build without checking its source commit.
- Updated `.github/workflows/android-kiosk.yml` on `main` in commit `5fa0ff63739835cc2ca36e1d6281e635bd2c7cee`: emulator smoke test now targets API 29/default image with headless options, and APK upload runs with `if: always()` so a smoke-test failure does not discard a successfully compiled APK.
- The new workflow run for that commit had not yet appeared when checked. Verify its run and artifact before proceeding with APK installation.
- Next: obtain/review photo of TS58 Wi-Fi Connected state; inspect new CI run; download latest APK artifact; verify package/version/ABI and commit provenance; install on TS58. Do not claim the APK is installed until the user confirms the physical install or a trusted device log confirms it.
