# JUICED Project Handoff — 2026-12-27 Evening

## Backup snapshot
- Repository: https://github.com/jxyspersonal-ux/Juiced-platform
- Snapshot branch: backup/2026-12-27-evening-handoff
- Snapshot base: current tip of work/ts58-independent-hardware-probe at time of branch creation.
- Existing backup branches include backup/handoff-2026-12-27 and multiple 2026-12-26 audit snapshots.
- Existing Library archive: /JUICED/Builds and /JUICED/Engineering. The Library contains APK archives/manifests and the 2026-12-26 engineering audit.
- This is a source-code/handoff snapshot, not a complete export of all ChatGPT conversations, device contents, supplier accounts, Stripe secrets, external databases, or every original photo. Do not commit secrets.

## Verified CI
- Backend workflow run 52142540278: SUCCESS. Project status records 57 backend tests passed, real HTTP station API smoke test, container build, and Docker Compose validation.
- Android workflow run 52142751030: SUCCESS. Job steps passed TS58 ABI verification/build, TS58 protocol unit tests, APK artifact upload, disposable backend integration setup, and Android emulator smoke test.
- Android workflow run 52141420838: SUCCESS; 21/21 instrumentation tests passed according to docs/PROJECT_STATUS.md.
- Latest APK artifact from run 52142751030:
  - artifact ID: 17989288466
  - archive: juiced-android-kiosk-debug-3071f600.zip
  - SHA-256: d6c10c70dbdd1eb98dbdc69c4d90f7b4a14cf4d308c1c8c9e2ec0f38e316ea9d
  - app-debug.apk size: 16,467,486 bytes (per prior manifest for the same build)
  - Debug build only; not a production release.

## Current implementation
- Android kiosk companion targets TS58 / Android 10 / 32-bit ARM; simulated reader and physical Stripe Reader M2 discovery paths.
- Backend FastAPI, database persistence/migrations, admin and device auth, Stripe Terminal token/PaymentIntent/webhook flow, vendor TERMS API client/callback parser, command outbox/worker, rental lifecycle, owner dashboard.
- Payment completion alone does not activate rental; activation requires verified Stripe payment and correlated station dispense confirmation.
- Hardware-release master gate JUICED_HARDWARE_RELEASE_ENABLED defaults false. Vendor dispatch is also disabled pending supplier verification.
- TS58 protocol codec primitives and metadata-only diagnostics exist. Vendor APK SeriesService configures /dev/ttyS7 at 115200, but that does not prove the battery-controller port. Command IDs and payload semantics are not fully verified. BW order format and physical effects remain unverified.

## Exact next engineering work
1. Continue the independent TS58 hardware-probe work with metadata-only/read-only diagnostics on the actual machine, after confirming supplier service/access conditions.
2. Preserve raw capture bytes, timestamps, device/port metadata, app/firmware provenance, and fixture provenance; do not fabricate frames, CRC examples, or controller semantics.
3. Validate decoder/checksum/telemetry against supplier-approved captures and map physical port and BW command/acknowledgement behavior.
4. Strengthen command idempotency, acknowledgement timeout/recovery, and uncertain-release reconciliation; no duplicate physical release on retry.
5. Keep actuator dispatch disabled until supplier authorization and physical protocol semantics are proven.

## Remaining location-readiness gates
- Supplier confirmation: account HTTPS endpoint, credentials provisioned securely, POST form encoding, callback authentication, TS58 firmware support, timeout/duplicate/stuck-order behavior, and battery/slot fields in rent/return callbacks.
- Actual TS58 physical diagnostic and verified controller port/protocol; then controlled dispense/return/fault tests with explicit authorization.
- Stripe sandbox secrets, webhook signing secret, Terminal Location, and physical M2 pairing/card-present test on TS58.
- Station-bound credentials enforced end-to-end and cross-station isolation tests (Issue #4).
- Production admin identity/MFA/roles, TLS hosting, monitoring/alerts, migrations, backup/restore rehearsal, incident/recovery procedures.
- Dashboard/browser review and operational workflows; location installation checklist, signage/pricing confirmation, network/power/cable safety, inventory and commission/revenue reporting.
- Full end-to-end rehearsal: quote -> payment -> confirmed dispense -> timed rental -> return -> inventory reconciliation -> refund/exception handling, all in sandbox/test hardware first.

## Safety restrictions
- No live Stripe charges.
- No vendor live dispatch.
- No serial writes or physical battery release.
- No production deployment or production-readiness claim.
- Keep hardware release disabled until the above gates pass.
