# JUICED Engineering Handoff — 2026-12-28 UTC

This is an evidence-based continuity checkpoint. Re-check GitHub before acting; workflow states can change after this snapshot.

## Goal
Reach controlled physical-test readiness for the TS58 without unsafe or unverified hardware operations.

## Current decision
NOT READY for battery dispense/return or any serial write. No live Stripe charges, production deployment, UART open/read/write, hardware dispatch, or battery release. Keep hardware gates fail-closed.

## Verified repository facts
- Repository: jxyspersonal-ux/Juiced-platform
- Default branch: main
- PR #108: explicit API target for the provenance-enabled TS58 driver. Head branch `release/ts58-explicit-api-target`, head SHA `6dadd80f0063e7fa82c3e58365791842e1e8a0bb`, base `release/ts58-provenance-current-driver`. CI run 52216653134 was in progress at the last check; native ABI/build step was in progress; protocol tests, APK upload/provenance, emulator smoke test were still pending.
- PR #111: physical Reader M2 discovery policy. Head SHA `208abeef79799c697bd8b7578bf004d2ecb91467`. Android workflow run 52215703750 completed successfully, including build, protocol unit tests, APK upload, emulator smoke test and instrumentation reports. This validates selection logic in CI, NOT a physical M2 pairing test.
- PR #107: UI guard tests for the physical M2 entry point. Latest head SHA at handoff refresh: `293a4287aced8521c3183581fd3884bc99a48db2`; CI run 52216827133 was pending at last check. Earlier run 52216679171 belonged to the prior head and must not be used to claim the latest commit passed.
- PR #2: TS58 independent hardware driver, head SHA `34fb6c1c68c25b23033315929dde8762fead6384`; draft, open.
- PR #3 uses the same head as PR #2 but targets main and is not mergeable; do not treat it as a separate implementation.
- PR #100 and PR #103 overlap in station-bound Stripe safety tests. PR #100 contains unique legacy-token and response/idempotency assertions; preserve those if consolidating with #103. A coordination comment was posted to PR #100.
- PR #85 is the customer-facing kiosk shell; issue #15 remains open until customer/operator separation and acceptance requirements are proven.
- Issue #23 remains operator-dependent: the configured staging credential must be provisioned as a station-bound credential. Do not alias `JUICED_PAYMENT_DEVICE_TOKEN` silently to a station credential.

## Backups created
- `backup/2026-12-28-pr108-explicit-api` -> PR #108 head SHA `6dadd80f0063e7fa82c3e58365791842e1e8a0bb`
- `backup/2026-12-28-ts58-driver` -> PR #2 head SHA `34fb6c1c68c25b23033315929dde8762fead6384`
- `backup/2026-12-28-reader-m2-gate` -> prior PR #107 head SHA `070fb96dbbdfaee15422e99135b7021f22b0b7d1`
- `backup/2026-12-28-reader-m2-gate-latest` -> latest PR #107 head SHA `293a4287aced8521c3183581fd3884bc99a48db2`
- `backup/2026-12-28-reader-m2-selection` -> PR #111 head SHA `208abeef79799c697bd8b7578bf004d2ecb91467`
- This handoff branch is based on PR #108 head.

## Next actions — do not repeat completed work
1. Re-check CI for PR #108 and #107. Do not report pending runs as passed.
2. If PR #108 fails, fix only the failing cause; otherwise await all required checks.
3. Ask operator to confirm the canonical staging API origin and its database. Never guess between Render services.
4. Provision and verify the station-bound credential for the intended staging service; never expose tokens in GitHub, logs, or chat.
5. Build the staging APK only after the origin and station credential are confirmed; verify APK SHA-256 and provenance.
6. Install the verified APK on the actual TS58 and confirm package/version/API host, without initiating physical release.
7. Obtain explicit supplier approval and exact port mapping before any read-only UART access. Preserve raw byte evidence and do not invent framing/checksum rules.
8. Only after independently verified read-only controller communication, review a separate controlled physical test plan.

## Coordination rules
- Compare PR base/head SHAs and changed files before starting work.
- Treat branches as work-in-progress even if no PR exists.
- One canonical implementation per feature; preserve unique tests when consolidating.
- Never equate a successful emulator test with physical hardware verification.
- Record new backup branch names and exact SHAs in the next handoff.
