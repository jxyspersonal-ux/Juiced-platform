# JUICED Project Continuity Handoff
Date: 2026-12-27
Repository: https://github.com/jxyspersonal-ux/Juiced-platform
Default branch: main
Checkpoint branch: backup/handoff-2026-12-27

## Purpose
This file preserves the current engineering state, decisions, constraints, and next actions so work can resume without relying on chat history.

## Verified latest change
Commit `20ef10578094e8e88eee8dee7631a8bd0bc28238` is present in this repository on branch `work/ts58-independent-hardware-probe`.
- Commit: https://github.com/jxyspersonal-ux/Juiced-platform/commit/20ef10578094e8e88eee8dee7631a8bd0bc28238
- Message: `fix(hardware): clarify bounded UART read completeness`
- File: `android-kiosk/app/src/main/java/com/juiced/payments/hardware/Ts58ReadOnlySerialTransport.kt`
- Change: `Capture(val bytes: ByteArray, val truncated: Boolean)` becomes `Capture(val bytes: ByteArray, val mayHaveMoreData: Boolean)`.
- The implementation sets the flag when `result.size == maxBytes` and documents that a full buffer may mean more bytes remain; one nonblocking read cannot prove truncation.
- Review conclusion: naming is more accurate and avoids claiming data loss without evidence.

## CI verification for commit 20ef105
Observed from GitHub Actions on 2026-12-27:
- Backend tests run #396, run ID `52140492316`, pull_request event: COMPLETED / SUCCESS.
- Its job completed all steps successfully, including backend tests, real HTTP station API smoke test, backend container image build, and Docker Compose validation.
- Android kiosk build run #329, run ID `52140486622`, push event: IN PROGRESS at last poll.
- Android kiosk build run #330, run ID `52140492308`, pull_request event: IN PROGRESS at last poll.
- In both Android runs, completed successfully: Java/Gradle setup, Android SDK verification, KVM setup, TS58 native ABI/debug APK build, TS58 protocol unit tests, debug APK upload, and integration dependency installation.
- In both Android runs, `Run Android emulator smoke test` was still IN PROGRESS at last poll. Therefore Android workflow is NOT YET VERIFIED end-to-end.
- APK artifact from run #329: `juiced-android-kiosk-debug`, artifact ID `17988371939`, size 15,935,156 bytes, SHA-256 `eb61bb7421aa9c01279a121491deeff3b7df99662a3625aba959e901ee1c162a`, expires 2027-01-26.
- APK artifact from run #330: `juiced-android-kiosk-debug`, artifact ID `17988760607`, size 15,935,157 bytes, SHA-256 `8478b4c2289f7ad3b005a19dae3920b5d2b41aa5dad73d5ed3abf0bbf1d05404`, expires 2027-01-26.
- Workflow job-log download returned a transient/not-found error while the job was still running; retry after completion if diagnostics are needed.
- No combined commit status entries were returned by the status endpoint; use workflow run/job conclusions as the current CI evidence.

## Branch integration caution
A compare of `main` against `work/ts58-independent-hardware-probe` reported `diverged`, with the work branch 313 commits ahead and 13 commits behind, merge base `f5d4ac2169b4ba3a1485e6a14229f50d285d265c`. Do NOT merge or rebase this branch blindly. The difference is broad and needs a deliberate review/reconciliation plan before any integration. Keep changes isolated until reviewed.

## Last repository state observed
The latest commit returned by the repository's recent-commit search on 2026-12-27 was:
- `1b47427e34933cff661edcd3208e272bafd920d7` — `ci(android): preserve JUnit reports for emulator verification`
Recent preceding work included:
- `19a4d606f2ef6264d0814aa61efbea3bba0b1870` — enforce instrumentation report verification
- `aea5278b11d3a275a06c84790ca6ea6df1c1c6b0` — expand emulator smoke coverage
- `36341a5a5695c25d5a34ed3fc40f9f06844525b4` — separate emulator and TS58 APK flavors
- `74d6eda5ad965d00ac8877dc1485e180e1b83fdc` — instrumentation tests against emulator ABI flavor
- `b44dd5a7ccba1bc5cd8ac0de47c3c02c28a249c9` — separate emulator and TS58 Android ABI flavors
- `0e65dc42d94ccb9d3622f6c85648b64025560006` — standalone POSIX emulator smoke test
- `9da640eb99adcd4071335e0347fa6603ada13068` — robust POSIX emulator smoke test script

## Project architecture and goals
JUICED is a multi-location power-bank rental platform combining Android kiosk software, a backend/API, Stripe Terminal payments, station/device management, rental lifecycle tracking, inventory, owner dashboard, advertising, reporting, and venue commissions.
Engineering priority is a reliable software foundation and auditable rental/payment lifecycle before enabling physical dispensing.

## Current engineering priorities
1. Re-poll Android runs #329 and #330 for final conclusions; inspect emulator smoke logs and JUnit/instrumentation reports.
2. Preserve both APK artifacts and record which build is the intended release candidate; do not install on physical TS58 until release gates and explicit approval.
3. Review why the TS58 work branch is 313 commits ahead / 13 behind main; prepare a safe, reviewed integration plan without blind merge/rebase.
4. Validate the receive-only TS58 capture and replay path using supplier-approved raw byte captures.
5. Preserve raw bytes, timestamps, capture metadata, fixture provenance, and integrity hashes; replay immutable fixtures through the decoder and validate deterministically.
6. Keep inbound framing, response boundaries, and checksum rules marked UNVERIFIED until grounded in supplier-approved captures or authoritative protocol documentation.
7. Continue backend/API, Android kiosk, dashboard/kiosk UI, and Stripe sandbox validation without enabling live operations.
8. Resolve secure station-bound credential provisioning (station bearer token and device identifier) through the approved provisioning flow; never commit credentials.

## Hard safety and scope constraints
- Hardware writes and dispatch remain DISABLED.
- No battery release/dispense commands.
- No serial write commands; UART work is receive-only/read-only.
- Do not invent framing, checksums, response lengths, or command semantics from incomplete evidence.
- Do not test physical battery operations until supplier-approved protocol evidence and safe controller communication are established.
- No live Stripe charges; use sandbox/test mode and simulated readers until explicitly validated and approved.
- No production deployment or production hardware enablement without explicit authorization and completed release gates.
- Preserve diagnostic logs and project files. Prior clean reinstall approval applied only to old APK/app artifacts, not diagnostic logs or project files.
- Do not expose, store, or commit API tokens, bearer tokens, secrets, private keys, or customer/payment data.
- Keep existing machines untouched during backend-first development.

## Prior known validation/context (historical; re-check before relying)
- A prior assistant report stated 53 backend tests passed; the real Stripe adapter was still a placeholder (501) at that point.
- A prior assistant report stated Android build, TS58 protocol unit tests, and emulator smoke test passed at one checkpoint, producing a debug APK artifact.
- The API URL previously used in staging was `https://juiced-api-5pii.onrender.com`.
- Station bearer token and device identifier still required secure provisioning at that checkpoint.
- Android/TS58 device is Android 10; emulator and TS58 APK flavors were separated in recent commits.
These are historical checkpoints, not proof of current status.

## Required verification record for each change
For every engineering change, record:
- commit SHA and branch
- exact workflow/run ID and commit SHA tested
- build result
- unit/protocol test result and test counts
- instrumentation/JUnit report availability and result
- emulator smoke-test result and logs
- APK artifact name, checksum, and flavor (if produced)
- hardware access mode (must remain receive-only/read-only)
- unresolved assumptions and blockers
Never label a change verified based only on a queued workflow.

## Immediate resume checklist
- Poll Android workflow runs `52140486622` and `52140492308` until completion.
- Inspect exact emulator failure logs if either run fails; do not infer a cause from status alone.
- Verify JUnit/instrumentation XML report contents and artifact presence.
- Review branch divergence before any merge/rebase.
- Review the receive-only capture/replay implementation and tests; keep protocol decoding conservative until approved raw fixtures are available.
- Update this handoff after each material milestone, preserving earlier checkpoints rather than silently overwriting evidence.

## Recovery principle
The Git repository is the source of truth for code and commit history. This handoff is a continuity index, not a substitute for Git history, CI logs, release artifacts, or raw supplier captures. Keep a second independent copy of important release artifacts and approved raw fixtures in an access-controlled backup location when available.


## Follow-up CI result update (2026-12-27)
- Android push run #329 / ID `52140486622` completed SUCCESS. The emulator booted and instrumentation completed 21/21 tests successfully. This includes HTTPS enforcement, station identity/auth, disposable real-backend integration, diagnostic screen launch, durable command journal, idempotency, retry identity, fail-closed recovery, and event outbox tests. The workflow step `Run Android emulator smoke test` passed.
- Run #329 full job log was inspected; XML instrumentation result reported 21 total, 21 passed, 0 failed. Build completed successfully.
- Android pull-request run #330 / ID `52140492308` remained IN PROGRESS at last poll. Its build, TS58 protocol unit tests, and APK upload had passed; emulator smoke was still running. Do not assume its result matches #329 until it completes.
- Backend run #396 / ID `52140492316` completed SUCCESS; backend tests, HTTP station API smoke test, container build, and Compose validation all succeeded.
- PR #2 and PR #3 are both OPEN and DRAFT, not merged. PR #2 targets `work/backend-test-coverage`; PR #3 targets `main`. PR #3 currently reports `mergeable: false`. No merge or rebase was performed.
- PR #2 description contains protocol details derived from prior APK analysis (including a serial frame and CRC description). Treat those details as investigative leads only; they do NOT replace supplier-approved raw TS58 captures for validating live inbound framing/checksum behavior.


## Additional Android CI diagnosis and fix (2026-12-27)
- Pull-request Android run #330 / ID `52140492308` completed FAILURE at the emulator instrumentation step. Native ABI build, TS58 protocol unit tests, and APK upload all passed.
- Exact failing test: `JuicedRealBackendIntegrationTest.emulatorConnectsToDisposableRealJuicedApiOverHttps`. The emulator received `java.net.ConnectException: Failed to connect to /10.0.2.2:53893`. The other 20 instrumentation tests passed.
- The disposable HTTPS API helper reported successful startup and provisioned an ephemeral station credential and rental. The workflow then invoked the helper on one script line and Gradle on a separate script line. The emulator-runner action executes/isolates script lines and cleans orphan processes; this separation is the likely reason the detached Uvicorn child was no longer reachable by the later instrumentation command. This is a log-supported diagnosis, but the fix is not considered confirmed until the next run passes.
- Fix committed on `work/ts58-independent-hardware-probe`:
  - `7da63ec63e9dffce94c25de0b5e9fdd982559c51` — consolidate disposable API startup and Gradle test execution into one shell invocation.
  - `5f1e107e34f5e64a203c42cbc7b6eab215422d96` — persist the disposable API PID for cleanup.
  - `41f735f8e3c2cbaa0786c193394a79d2bdaf59ab` — retrigger the workflow after both changes; this is the current tested head at the time of this note.
- New Android workflow run #334 / ID `52141420838`, PR event, was queued for head `41f735f8e3c2cbaa0786c193394a79d2bdaf59ab`. At the time of this note it was still running the Android build; emulator result not yet available.
- Current branch comparison against `main`: diverged, 316 commits ahead / 13 behind, 67 changed files. Do not merge/rebase blindly.
- No physical TS58 access, serial reads/writes, battery release, live Stripe payment, or production deployment was performed.


## Artifact preservation update (2026-12-27)
- Downloaded Android workflow #334 artifact ID `17989311009` before its Actions retention expiry and uploaded the ZIP to ChatGPT Library:
  `/JUICED/Builds/juiced-android-kiosk-debug-41f735f8.zip`
- Verified the archived ZIP by materializing it from Library and recomputing SHA-256. ZIP digest matches GitHub artifact digest exactly:
  `78a424f4e2369277e0433cb2e4443e6f09141021bb124e37d2e4a1986144bc`
- Extracted APK filename: `app-debug.apk`; size `16,467,486` bytes; SHA-256:
  `d80207e3b50c383a67d1b56525b3cd7e03e4ce8680fccae62f8a5c29414fe9e5`
- Uploaded matching manifest to:
  `/JUICED/Builds/juiced-android-kiosk-build-manifest-41f735f8.txt`
- This is a debug APK archive from commit `41f735f8e3c2cbaa0786c193394a79d2bdaf59ab`. Build, TS58 protocol unit tests, and artifact upload passed. Emulator smoke test in run #334 was still in progress at the time of this note; the APK is not yet fully release-verified.


## Latest live CI poll (2026-12-27 17:02 UTC)
- Android run #334 / ID `52141420838` is now IN PROGRESS on commit `41f735f8e3c2cbaa0786c193394a79d2bdaf59ab`.
- Completed successfully in this run: Android SDK/KVM checks, TS58 ABI build, protocol unit tests, debug APK upload, and disposable backend dependency installation.
- The Android emulator smoke/instrumentation step started at `2026-12-27T17:00:55Z` and remained in progress at the last poll. Do not call the run green until this step and the job conclude successfully.
- Artifact ZIP and manifest are now preserved in Library as recorded above, independent of GitHub's 30-day Actions artifact expiry.


## Emulator, integration, and release-lock update (2026-12-27)
- Android run #334 / ID `52141420838` completed SUCCESS on commit `41f735f8e3c2cbaa0786c193394a79d2bdaf59ab`. The emulator integration test connected to the disposable HTTPS JUICED API successfully; all 21/21 instrumentation tests passed, 0 failed. This confirms the earlier `10.0.2.2` connection-refused failure was resolved by keeping API startup and Gradle instrumentation in the same shell process.
- Backend run #399 / ID `52141420886` completed SUCCESS on the same checkpoint: 56 pytest tests passed, the real HTTP station API smoke test passed, the backend container built, and Docker Compose validation passed.
- Review of run #334 logs found that the ephemeral disposable station bearer credential was printed in instrumentation diagnostics. It was generated by the disposable CI backend and was not a production credential; that backend was terminated at job completion. Follow-up commit `50f355c7928abbe0bc036c6022abafb285f710fc` adds GitHub Actions masking for the disposable device token and test certificate before Gradle instrumentation. Android run `52142263649` is validating this logging change; do not mark that run complete until its result is polled.
- Added a separate master safety gate, `JUICED_HARDWARE_RELEASE_ENABLED`, defaulting to `false`. It blocks dispense command creation, worker dispatch, station command polling, and station acknowledgement even if a local transport or vendor flag is accidentally enabled. The owner dashboard now reports the gate state. Simulated dispatch tests must explicitly set this gate to true; this does not authorize any physical hardware operation. The environment example and backend README document the default locked state.
- Safety-gate implementation commits on `work/ts58-independent-hardware-probe`: `d91f2288f714eefe82c8dcc458726873d3883632`, `14c9fac89d43738e369e03ea8d60280224700a5f`, `8a5d4344903cefbfc735ae3be477b79283b58b1c`, `b079ebca2ebd54f12dbe04ea7727da9f7e92b3f2`, `fff18369bdc1db04b89cbef81581fe9adc9d5dea`, `659a862bbb8dd2763c068b5b64e2e70cd00f9e26`, `a7244b50b65add4fc14ff56674800c5573467121`, `c5f0f95c5b5af658b3094371e4d7b8f4401878fb`, and `0d789a43c6386a172c85da3e3b3e43b82ad35810`.
- Latest backend validation run `52142540278` is in progress against the safety-gate changes. Latest Android logging-mask run `52142263649` is also in progress. Re-poll both before claiming the new commits are verified.
- Branch topology review: `work/ts58-independent-hardware-probe` is 326 commits ahead / 13 behind `main`, with 67 changed files. It is exactly 231 commits ahead of `work/backend-test-coverage` and 0 behind that branch. The backend branch itself is 85 commits ahead / 13 behind `main`. PR #2 and PR #3 use the same hardware branch as head but target different bases. Treat this as a stacked integration: reconcile the backend base against current main first, then review the 231-commit hardware layer. Do not merge or rebase blindly.
- Offline TS58 capture/replay review confirms the fixture model preserves raw read chunks, timestamps, provenance, and SHA-256; replay is offline and profile-driven. Existing unit fixtures use synthetic bytes and delimiters. No supplier-approved raw TS58 receive capture exists, so no production inbound framing, checksum, or acknowledgement rule is validated.
- Stripe integration review confirms the backend rejects non-test Stripe keys, creates card-present PaymentIntents in test mode, verifies signed webhooks, and the Android controller performs collect-then-process followed by server-side rental-status polling. CI integration tests use a disposable backend and do not create live charges. Actual Stripe sandbox reader testing with a configured test Terminal Location and simulated reader has not yet been performed.
- No physical TS58 access, serial reads or writes, battery release, live Stripe charge, or production deployment was performed. The master release gate remains false by default; supplier-approved raw captures remain mandatory before validating inbound protocol rules.


## Follow-up verification and integration review (2026-12-27)
- Backend run 52142540278 completed SUCCESS on the safety-gate code: 57 pytest tests passed, HTTP station API smoke test passed, backend container build passed, and Docker Compose validation passed.
- Added five Android UI smoke tests to the existing TS58 diagnostic screen test, restoring coverage for the current sandbox payment workflow: safety boundary text, required station/Stripe fields, safe response when reader discovery is attempted without initialization, blocking payment without a rental ID, and safe disconnect without a Terminal session. The updated suite is now six UI tests plus the existing protocol/backend integration tests.
- Android run 52142263649 was cancelled during cleanup when the newer UI-test commit was pushed; it is not treated as a failure. Latest Android run 52142751030 is queued/in progress on the newer branch and must complete before the expanded UI suite is considered verified.
- Latest branch comparison is 328 commits ahead / 13 behind main, 67 changed files. PR #2 remains open/draft and reports mergeable; it targets work/backend-test-coverage and currently contains 243 commits / 52 files. PR #3 remains open/draft and reports unmergeable; it targets main and contains 328 commits / 67 files. No merge/rebase performed.
- The 13 main-only commits since the common ancestor are specifically Android CI stability work. Four overlapping paths require manual reconciliation: .github/workflows/android-kiosk.yml, android-kiosk/app/build.gradle.kts, android-kiosk/app/src/androidTest/java/com/juiced/payments/MainActivitySmokeTest.kt, and android-kiosk/scripts/ci-emulator-smoke.sh (present on main, absent on the hardware branch). The main smoke test file tests the older payment-only screen; the hardware branch current screen combines diagnostics and sandbox payments. The branch expanded six-test UI suite now covers both concerns. The workflow must combine main robust standalone POSIX emulator boot/diagnostic approach with the branch disposable HTTPS backend integration while retaining the single-shell API lifetime fix and credential masking. Gradle must retain both the emulator-compatible ABI and TS58 ARMv7/native CMake requirements. This is a review plan only, not an integration.
- Stripe code review: backend refuses live Stripe secret keys and only permits sk_test_ keys; the Android Terminal flow is collect-card then process-payment and polls server state. CI tests mock Stripe calls. No actual sandbox reader session or Stripe sandbox transaction has yet been run; configure test secrets and Terminal Location in a secure secret store, never in chat.
- The master hardware release gate remains default false. No hardware command, physical battery release, UART read/write, live Stripe charge, or production deployment was performed.


## Android run #336 artifact preservation (2026-12-27)
- Android run 52142751030, commit 3071f600b0867e5e0efa651e8888d894e0c4bcea, successfully completed TS58 native ABI build, TS58 protocol unit tests, APK artifact upload, and disposable backend dependency setup. Emulator smoke test was still in progress at last poll; do not mark run green until it completes.
- Downloaded GitHub artifact 17989288466 and verified the downloaded ZIP SHA-256 matches GitHub's artifact digest: d6c10c70dbdd1eb98dbdc69c4d90f7b4a14cf4d308c1c8c9e2ec0f38e316ea9d.
- Extracted APK app-debug.apk: 16,467,486 bytes; SHA-256 629b782b33436b281280102f383fd2d1ed9676e730aed1288d5947b8e4412caf.
- Archived the ZIP, extracted APK, and build manifest in Library under /JUICED/Builds/ with filenames juiced-android-kiosk-debug-3071f600.zip, juiced-android-kiosk-debug-3071f600.apk, and juiced-android-kiosk-build-manifest-3071f600.txt. ZIP and APK are preserved independently of GitHub artifact expiry.
- Current Android workflow uploads the APK but does not yet upload raw connected instrumentation JUnit XML as a separate artifact. Inspect the completed emulator job logs for test counts and add an always-run JUnit/report artifact upload step in a subsequent CI update. Do not interrupt the currently running emulator step solely to add that upload.
- No physical TS58 access, serial writes, battery releases, live Stripe charges, or production deployment.


## Android run #336 completed and CI report archival improvement (2026-12-27)
- Android run #336 / ID `52142751030` completed SUCCESS on commit `3071f600b0867e5e0efa651e8888d894e0c4bcea`. All job steps completed successfully, including native ABI/debug APK build, TS58 protocol unit tests, APK upload, disposable backend dependency setup, and Android emulator smoke test.
- Full job log confirms `connectedDebugAndroidTest` ran 26 instrumentation tests: 26 passed, 0 failed, 0 skipped. The XML reporter generated `android-kiosk/app/build/outputs/androidTest-results/connected/debug/TEST-emulator-5554 - 15-_app-.xml`. HTTPS integration with the disposable real JUICED API passed, including the previously failing `emulatorConnectsToDisposableRealJuicedApiOverHttps` test. All six MainActivity smoke tests passed, as did the StationCommandJournal tests.
- The earlier emulator connection-refused issue is resolved in this run. The API startup and Gradle instrumentation run within one shell invocation; the test process successfully reached the disposable HTTPS API at the emulator host gateway.
- Run #336 APK artifact 17989288466 was already downloaded, checksum-verified, and independently archived in Library as described in the preceding section. It is a debug artifact; this CI pass is not a production release approval or physical TS58 validation.
- Identified and fixed a CI observability gap: workflow `.github/workflows/android-kiosk.yml` previously uploaded the APK but not the raw connected instrumentation JUnit XML. Commit `97624af219664fd8f3e617d0cfa439e9d1fcf22f` on `work/ts58-independent-hardware-probe` adds an `if: always()` upload step named `juiced-android-instrumentation-reports`, archiving connected XML, Android test reports, and additional instrumentation output for 14 days. The workflow change should trigger a new Android CI run; verify that run and confirm the report artifact is actually present before considering this improvement complete.
- Run #336 warnings include deprecated setup-java@v4 / Node 20 action runtime notices. They did not fail the build; review and update action versions in a separate controlled CI maintenance change after verifying compatibility.
- Safety status unchanged: hardware release master gate remains default false. No physical TS58 access, UART read/write, battery release, live Stripe charge, or production deployment was performed.


## CI validation of JUnit artifact upload change (2026-12-27)
- Branch head is now `97624af219664fd8f3e617d0cfa439e9d1fcf22f` (`ci(android): archive instrumentation test reports`).
- Pull-request Android workflow run #345 / ID `52143516123` is IN PROGRESS. The job has reached Gradle setup; the new `Upload Android instrumentation test reports` step is present in the job plan after emulator smoke testing. Verify it completes and that artifact `juiced-android-instrumentation-reports` contains the JUnit XML.
- Pull-request backend workflow run #415 / ID `52143516096` is IN PROGRESS; dependency installation passed and backend tests are running. Re-poll both runs before recording final results.
- No PR merge/rebase or hardware operation was performed.


## Capture fixture provenance hardening and latest CI state (2026-12-27)
- Hardened `Ts58CaptureProvenance` / `Ts58CaptureFixture` in commits `6aeb54f935dfd5d7d6f3f442724a6380073de4e3`, `c3a733f36b50179c30e4493b4b86c578da38ec17`, `b41e7680bd93839e39e4619f3921cf47c4092d19`, `2d6612c469d2b3b2a4298f3b51dbbf2e35f1ca15`, and `d842c8647d0e841d13663e971e597c0cc42690a5` on the development branch.
- Fixture provenance now requires explicit capture start/end UTC timestamps, data bits, parity, and stop bits in addition to station model, firmware, port, baud, method, approval reference, and notes. Current supported capture profile is explicitly 115200 8-N-1. Each chunk timestamp must be monotonic and within the declared capture window. SHA-256 is still checked over exact concatenated raw bytes, and original chunk boundaries remain preserved for replay.
- Added tests for capture-window enforcement and rejecting unsupported/incomplete serial settings. Synthetic fixture notes explicitly state that test bytes are not a TS58 capture. No supplier-approved raw receive capture exists; no inbound frame delimiter, checksum, or acknowledgement behavior is being inferred.
- Updated `docs/TS58_CAPTURE_AND_PROTOCOL_VALIDATION.md` to document the complete metadata contract.
- Backend CI run #415 / ID `52143516096` passed on commit `97624af219664fd8f3e617d0cfa439e9d1fcf22f` (backend tests, HTTP station API smoke test, backend image build, Compose validation). Newer latest-commit backend run #420 / ID `52143866582` is still in progress at dependency installation; do not mark latest commit green until complete.
- Latest-commit Android run #354 / ID `52143866585` and duplicate push run #353 / ID `52143860034` are in progress at `Verify TS58 native ABI and build debug APK`; protocol unit tests, emulator smoke, and JUnit report upload have not yet completed for latest commit. An earlier Android run #345 was canceled after the new report upload step ran, before protocol tests/emulator; it did not establish artifact contents. Confirm the latest Android run uploads `juiced-android-instrumentation-reports` with JUnit XML.
- Latest branch commit is `d842c8647d0e841d13663e971e597c0cc42690a5`. A remaining test constructor omission was found by source review and fixed in this commit before treating the fixture changes as verified.
- Continue only after latest-commit CI completes. No PR merge/rebase, physical UART access, serial writes, battery release, live payment, or production deployment performed.
