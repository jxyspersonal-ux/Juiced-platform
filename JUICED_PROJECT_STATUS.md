# JUICED Project Status

**Status revision:** 108  
**Last updated:** 2026-12-30 22:54:08 UTC
**Overall completion:** 60.1% (provisional, weighted estimate)  
**Synchronization:** Refreshed from current GitHub state. Revision header reconciled with the appended session records through revision 108; this remains the sole canonical status file.
**Physical battery testing:** NO-GO

This file is the canonical project progress record. Update it only after fetching the latest repository state and reconciling active PRs, issues, assignments, and exact-head CI. Do not count open PRs as completed work. A passing workflow on an older SHA does not validate a newer head. Estimates below are planning judgments based on the evidence cited; unverified functionality receives no verified-completion credit.

## Weighted engineering progress

Formula: overall = sum(area weight × area completion). The area percentages are estimated implementation/verification maturity, not test coverage. Physical acceptance remains separately gated and is not claimed.

| Engineering area | Weight | Area completion | Weighted contribution | Evidence and remaining gates |
|---|---:|---:|---:|---|
| Hardware & serial communication | 20% | 20% | 4.0% | TS58 evidence worksheet and gated read-only access work exist (PRs #101/#105); correct controller port, supplier-approved read-only communication, response framing/checksum, acknowledgements and recovery remain unverified. No serial writes or battery release. |
| Android & kiosk | 15% | 92% | 13.8% | Current kiosk/driver builds and M2 selection work exist (PRs #102/#105/#108/#111); PR #108 current-head Android CI passed; PR #107 current-head Android CI is queued; final customer-facing checkout/APK validation remains. The customer UI is not considered fully accepted. |
| Payments & Stripe | 15% | 70% | 10.5% | Station-bound Terminal integration and regression coverage in #99/#100/#103; staging credential/Terminal location/webhook configuration and controlled test-mode reader transaction remain. No live charge. |
| Backend & API | 15% | 85% | 12.75% | Active FastAPI service, station-bound auth/payment changes, API contracts and request logging exist; reconcile stacked branches, migration/runtime parity, deployment configuration and full integration behavior. |
| QA & security | 15% | 70% | 10.5% | Security headers, request correlation, station ownership and fail-closed release-gate tests exist; finish current-head validation, integration regression, and review remaining security gaps. |
| Dashboard & business features | 10% | 55% | 5.5% | Owner dashboard, inventory visibility, campaign/business features exist in parts; reconcile current backend/UI compatibility and close campaign analytics gap (#49) without exposing station credentials. |
| End-to-end integration & deployment readiness | 10% | 30% | 3.0% | Runbooks and staging work exist; canonical API/credential configuration, customer checkout-to-webhook flow, artifact review, operational rehearsal and physical acceptance remain. |
| **TOTAL** | **100%** |  | **60.05% → 60.1%** | Rounded to one decimal place. |

**Implementation progress vs verification:** The area estimates above combine implementation maturity with the evidence available, but do not assert physical verification. The key physical hardware deliverables remain unverified; the physical acceptance test milestone is 0% complete.

## Session record — canonical status bootstrap

- **Task:** Establish the required canonical `JUICED_PROJECT_STATUS.md` and weighted baseline.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed by this commit; baseline is provisional pending engineering-area owners' evidence.
- **Completion evidence:** Confirmed repository default branch is `main`; confirmed `JUICED_PROJECT_STATUS.md` did not exist on `main`; inspected current open PR inventory and the checkpoint in PR #112 (`docs/PROJECT_STATUS.md`). The checkpoint reported 60% overall, Android 92%, backend 85%, Stripe/security 70%, staging 45%, TS58 hardware 20%, and physical acceptance 0%. The weighted area model here explicitly includes dashboard, QA/security, and E2E/deployment as separate weighted areas.
- **Tests performed:** GitHub repository metadata, default branch, canonical path lookup, current open PR list, PR metadata for #105/#107/#108/#111/#112/#114, and checkpoint patch review.
- **Test results:** Repository reads succeeded. This task does not modify runtime code and requires no software test.
- **Remaining dependencies:** Engineering owners must confirm their area percentages with current-head CI and acceptance evidence; project manager must reconcile stacked PR dependencies and task ownership.
- **Physical testing required:** No for this documentation bootstrap. Physical battery acceptance remains blocked.
- **Files changed:** `JUICED_PROJECT_STATUS.md`.
- **Commit / PR:** This commit on `main`; record commit SHA after GitHub confirms it.

## Active workstreams and ownership evidence

GitHub is the shared auditable coordination surface. The linked repository does not expose private task state in separate ChatGPT conversations, so do not claim visibility into other agents' private work or invent their percentages. PR/issue records are the available assignment evidence.

| Workstream | Current GitHub evidence | Coordination note |
|---|---|---|
| TS58 hardware driver and diagnostics | PRs #2/#3 | Same working branch; inspect branch/base relationship and exact current head before changes. Do not duplicate. |
| Supplier-approved receive capture | PR #105 | Current head observed: `f33d80525f166307862a902a76893d96c41e5460`; checkpoint reports Android CI passed on that head. This is an access safeguard, not proof of controller communication. |
| APK provenance | PR #102 | Active; verify current-head workflow before accepting result. |
| Explicit TS58 API target | PR #108 | Current head observed: `6dadd80f0063e7fa82c3e58365791842e1e8a0bb`; Android CI run `52216653134` passed. |
| Stripe M2 physical reader selection | PR #111 | Current head observed: `208abeef79799c697bd8b7578bf004d2ecb91467`; checkpoint reports Android CI passed. |
| M2 discovery UI safety tests | PR #107 | Current head `293a4287aced8521c3183581fd3884bc99a48db2`; Android CI run `52216827133` passed, including emulator smoke test and instrumentation report upload. PR remains stacked on #111 and open. |
| API liveness/readiness | PR #114 | Test-only SQLite fixture repair commit `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`; backend workflow `52217851871` passed all backend tests, HTTP station API smoke test, container build and Docker Compose checks. Production readiness behavior was not changed. |
| OpenAPI route/auth and request/response contract conformance | PR #122 / Issue #55 | Current head `6598a30c86e302ea6d0e73f73d904858602f3390`; previous exact-head workflow `52219682416` passed. New C2 additions specify location-create, machine-register, and pricing-upsert request/response/error schemas with tests; workflow `52220500253` failed due to malformed YAML in the initial schema edit; repaired by commit `6d575af429fb870c56cafbe820a4696cfe2e28cf`. Current exact-head workflow `52220635616` passed (63 tests, OK). Earlier C1 route/auth/path-param/status/idempotency/placeholder checks remain on branch. Broader remaining route schemas and observed-runtime conformance remain open. |
| Android Keystore station credential storage tests | PR #116 | Current head `5760c8175444507976139f2009b4c79506f13b36`; exact-head Android workflow `52218021039` completed successfully. Job `161477112058` ran the Android emulator instrumentation suite: 32 of 32 tests passed, including all six `DeviceCredentialStoreTest` cases (AES-GCM round-trip without plaintext preferences, clear removes Keystore key, corrupt ciphertext fails closed, missing ciphertext/IV cleanup, blank-token rejection). Emulator smoke tests and protocol unit tests also passed; instrumentation report artifact `18019356436` uploaded. This validates the PR's Android-side credential-store tests in CI, not physical TS58 Android 10 behavior or live credential provisioning. PR #116 remains open/draft. |
| SQLite backup/restore retention safety | PR #64; duplicate stacked PR #121 | PR #64 head `c3977dbebc2c103d11869982af772ca96dd4dd1c` includes SQLite online backup, manifest/integrity/foreign-key checks, retention, non-destructive restore with atomic no-clobber publication, failure cleanup, systemd/alert host-prerequisite instructions, and two added missing-file tests; exact-head workflow `52221358356` passed all 15 targeted backup/restore tests. PR #121 `f4d898a066e2d27362c9a69598ed06ccfe2bb16a` still duplicates the earlier no-clobber change, is stacked on older PR #64 head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`, and has no exact-head workflow run. Issue #51 remains open: no selected-host timer, encrypted/off-host backup destination, failure-alert delivery, approved cadence/RPO/RTO, or operational restore rehearsal is evidenced. Reconcile/close duplicate #121 only with owner approval. |
| Customer rental idempotency concurrency/restart and migration preflight | PR #117 | Current head `2f1f001bef5729dad4d9b6926f87d0e089912a13`; exact-head backend workflow `52219036347` passed. Preserve its migration/idempotency scope and reconcile branch dependencies before merging. |
| Owner dashboard safe rendering | PR #42 → PR #84 | PR #84 current head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`; exact-head browser workflow `52220770142` passed. PR #84 remains stacked on open/draft parent PR #42 (`3d476e67cb66ed6d0bc78ec21c111bd6ce4da9f0); CSP validation remains outstanding. |
| Customer kiosk shell / checkout recovery / UI tests | PRs #85/#86/#77 | Existing active work; do not duplicate. |
| Station-bound Stripe integration and tests | PRs #99/#100/#103 | Stacked/overlapping work; reconcile before merge or new implementation. |
| Campaign impression/click analytics | Issue #49 and design PR #83 | Implementation gap identified; legacy admin-only ingest cannot be exposed to kiosk. Requires reviewed station-authenticated design and active-service compatibility. |
| Render staging credential/service split | Issue #23; PRs #87/#92/#99/#103 | The latest issue audit confirms `juiced-stripe-staging` (branch `feature/stripe-terminal-sandbox`) uses `JUICED_PAYMENT_DEVICE_TOKEN` as a payment-device bearer token but lacks the newer station identity/provisioning routes. `juiced-api-5pii` has the newer station identity flow but is a separate service/database without the matching Stripe secret/webhook configuration. The integration branch contains the station credential provisioning endpoint and identity route; no one coherent staging deployment is verified to contain both. Do not alias or copy credentials, and do not deploy without explicit owner approval. |
| Stripe fees and adjustments | PRs #76/#97 and Issue #18/#95 | Dependent work; actual BalanceTransaction fee evidence required before reporting net/commission. |

## Physical testing decision

**NO-GO for physical battery dispensing or return.**

Before any supervised physical acceptance test:
1. Confirm canonical staging API and provision a station-bound credential for the actual TS58.
2. Complete and validate customer-facing kiosk pricing, rental creation, durable checkout recovery, Stripe Terminal test-mode payment and webhook reconciliation.
3. Obtain written supplier authorization for the exact read-only access procedure and confirmation the supplier service can safely be stopped.
4. Confirm the physical controller port using approved evidence; do not assume `/dev/ttyS7` or `/dev/ttyS1`.
5. Verify actual response framing, checksum coverage, byte order, command/response semantics, acknowledgements, timeout and recovery from trustworthy evidence. Do not infer missing protocol details.
6. Keep hardware dispatch disabled until a reviewed driver can demonstrate idempotent command recovery.
7. Only then plan a separate, supervised, explicitly approved battery dispense/return acceptance test.

Until these gates pass: no serial writes, guessed protocol frames, physical battery release/return, live Stripe charges, production deployment, or enabling hardware dispatch.

## Update protocol

1. Fetch latest `main`, this file, active PRs/issues, and exact-head workflow results before starting work.
2. Check the revision and timestamp. If this file is older than 30 minutes, refresh GitHub state; age alone is not proof of incorrectness.
3. Confirm the intended task is not already claimed by an active PR/issue.
4. After meaningful work, fetch this file again and reconcile concurrent edits. Never overwrite a newer blob SHA.
5. Increment revision by one, append a task record with evidence/tests/dependencies/physical-test impact/files/commit or PR, and recalculate the weighted total only when evidence justifies it.
6. Commit the update. Then refresh GitHub and verify the commit/file content.
7. If GitHub cannot be accessed, report exactly: **SYNC WARNING — Local project status may be outdated. Overall completion percentage is not confirmed.**

## Sources

- Repository: https://github.com/jxyspersonal-ux/Juiced-platform
- Engineering checkpoint reviewed: PR #112, file `docs/PROJECT_STATUS.md`, head `92d8db9b317f0b68a887ddfd4bb198570d3e0b2d`.
- Current active PR inventory, exact-head workflow states and failed PR #114 job log fetched from GitHub at 2026-12-28 03:32 UTC.


## Session record — synchronization refresh and duplicate reconciliation (revision 002)

- **Task:** Reconcile this chat with the canonical progress file and current shared GitHub state; prevent a competing status source.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed.
- **Completion evidence:** Read the canonical `JUICED_PROJECT_STATUS.md` from `main` at blob `e18be38bafda0ef31ec72cbfc2a91b4a3a2486d5`, revision 001, official weighted estimate 60.1%. Confirmed that another session committed the canonical file while this session was bootstrapping a duplicate. Closed duplicate PR #115 without merging; the main-branch file remains the sole source of truth.
- **Tests performed:** Refreshed repository metadata, branch inventory, open PRs/issues, exact PR head SHAs and corresponding workflow runs. Inspected failed PR #114 workflow job `161474748289`.
- **Test results:** PR #108 Android CI run `52216653134` passed. PR #105 Android CI run `52215424960` passed. PR #111 Android CI run `52215703750` passed. PR #107 Android CI run `52216827133` was queued. PR #2/#3 shared head `bf53a11a48f09c5e5ddc5318f8232e5221ecef58`: backend run `52217225703` passed; Android run `52217225690` was skipped. PR #99 run `52210752545`, PR #100 run `52214887643`, and PR #103 run `52212147524` passed backend CI on their recorded heads. PR #114 run `52217276268` failed: 61 passed, 1 failed; `tests/test_health_readiness.py::test_readiness_passes_when_database_and_required_schema_are_available` expected 200 but got 503. Captured log shows SQLite cross-thread connection handling during TestClient execution; this is a test/engine setup symptom to investigate, not proof that production readiness should be weakened.
- **Remaining dependencies:** PR #114 owner must diagnose and repair its failing test. PR #107 must complete its queued current-head CI. PR #2/#3 branch ancestry must be reconciled. Supplier authorization, service isolation, controller identification, protocol evidence, staging credential and full sandbox/physical acceptance gates remain.
- **Physical testing required:** No for this synchronization task. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md`.
- **Commit / PR:** Revision 002 status update on `main`; commit SHA recorded by the GitHub Contents API response.


## Session record — active-work refresh and unclaimed-task audit (revision 003)

- **Task:** Refresh active CI/PR state and identify the next genuinely unclaimed engineering task without duplicating existing work.
- **Responsible area:** Project coordination / cross-workstream verification; reviewed dashboard/business analytics and backend API dependencies.
- **Status:** Completed audit; no new implementation branch opened because the candidate issue already has an active design contract and its implementation prerequisites are not yet satisfied on the integration branch.
- **Completion evidence:** Re-read this canonical file at revision 002 before proceeding. Refreshed current PR heads, open issues, branches and Actions runs. Confirmed PR #108 current head `6dadd80f0063e7fa82c3e58365791842e1e8a0bb` passed Android CI run `52216653134`; PR #107 current head `293a4287aced8521c3183581fd3884bc99a48db2` is still running Android CI run `52216827133`; PR #114 current head `4eac04e7d867026a17013c15d269e0133c2b0d77` remains failed in backend CI run `52217276268`; PRs #2/#3 share head `bf53a11a48f09c5e5ddc5318f8232e5221ecef58`, whose backend run `52217225703` passed while Android run `52217225690` was skipped. Issue #49 has no assignee and PR #83 contains only a design contract, not implementation. The active FastAPI integration branch has station-device authentication middleware, but its models and API do not yet expose the campaign/targeting data required by the contract; issue #4 remains open on main. Therefore issue #49 is a valid future implementation candidate, but its prerequisite campaign model/targeting contract and dependency on station-auth integration must be resolved before safely enabling event ingestion.
- **Tests performed:** GitHub API reads for repository, branches, all active PRs/issues, exact PR heads, Actions runs; inspected PR #83 contract and active integration branch `backend/app/main.py`, `backend/app/security.py`, `backend/app/models.py`, `backend/tests/test_device_auth.py`.
- **Test results:** PR #108 Android CI passed. PR #107 current-head Android CI in progress. PR #114 backend CI failed; current status file retains its diagnosis. PR #2/#3 backend CI passed on current recorded head; Android workflow was skipped, not passed.
- **Remaining dependencies:** PR #114 owner must resolve its readiness-test failure; PR #107 needs current-head CI completion; PR #2/#3 Android CI must run on the current shared head; issue #49 requires campaign/targeting persistence and station-auth integration before implementation can be safely activated.
- **Physical testing required:** No for this audit. Physical battery acceptance remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md`.
- **Commit / PR:** This revision 003 update on `main`; verify commit SHA and refreshed content after push.


## Session record — Render staging identity and credential boundary audit (revision 004)

- **Task:** Verify the exact semantics of the staging payment-device token and compare the deployed Render services with the station-bound FastAPI integration.
- **Responsible area:** Backend/API, Payments & Stripe, deployment integration.
- **Status:** Audit completed; service-selection and provisioning dependency remains open.
- **Completion evidence:** Read all four comments on issue #23, including the latest Render audit. Confirmed `juiced-stripe-staging` uses `JUICED_PAYMENT_DEVICE_TOKEN` as a payment-device bearer token on the legacy Stripe staging branch; that deployment lacks `/api/v1/device/identity` and the newer station-bound provisioning flow. The separate `juiced-api-5pii` service runs the newer station identity/provisioning branch but is not the same deployment/database and does not show the Stripe secret/webhook configuration. Reviewed PR #99 and `integration/pricing-webhook-safe`: the FastAPI implementation has `/api/v1/admin/machines/{machine_id}/device-credentials`, stores only the SHA-256 token hash, returns the raw token once, and exposes a non-secret identity endpoint returning machine ID and station DID. This is source evidence, not proof of deployed configuration.
- **Tests performed:** Read-only issue #23 comment audit; reviewed PR #87 documentation, PR #92 rejection test, PR #99 implementation diff, and the active integration branch's `backend/app/main.py`, `backend/app/models.py`, and `backend/tests/test_device_auth.py`.
- **Test results:** No tests rerun. Relevant backend CI runs previously passed on their recorded heads: PR #99 `52210752545`, PR #100 `52214887643`, PR #103 `52212147524`. No credential values were read, copied, rotated, or revoked.
- **Remaining dependencies:** Owner must select and approve one canonical staging service/database containing both station-bound device identity and Stripe Terminal configuration. Provision the station DID/credential on that exact service and verify the non-secret identity response and wrong-station rejection. Do not copy/alias credentials between services.
- **Physical testing required:** No for this audit. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md`.
- **Commit / PR:** Revision 004 committed to `main`; verify the returned commit SHA and refresh the file after update.


## Session record — synchronization refresh and duplicate-task audit (revision 005)

- **Task:** Refresh canonical status and audit candidate work for duplication before opening another engineering task.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed audit; no new implementation branch opened because reviewed candidates already have active PR coverage or require unresolved product/security prerequisites.
- **Completion evidence:** Re-read the canonical status file from `main` immediately before this update (blob `045f4554b6ef817400a7ff24b24f3aea17ba7e49`, revision 004, official weighted completion 60.1% (provisional, weighted estimate)  ). Confirmed Issue #55 is already addressed by open PR #59 (OpenAPI route/security conformance workflow; its recorded current-head workflow runs succeeded). Confirmed Issue #19 is covered by open PR #90 (migration 0006/0007 upgrade instructions and read-only schema preflight). Confirmed Issue #45 has only a preview-only first slice in PR #78; full anonymization requires an approved retention policy and additional safeguards, so no mutation implementation was started. Confirmed PR #114's SQLite/TestClient thread-affinity failure already has a precise diagnosis comment on its conversation; do not post a duplicate or alter the owner's branch. Issue #49 remains dependent on station-authenticated event ingestion and campaign targeting data; PR #83 is design-only.
- **Tests performed:** Refreshed repository metadata, canonical status, all open PRs/issues, current branch refs, PR #59/90/78 diffs, and current Actions runs for PR #107 and PR #114.
- **Test results:** PR #107 current head `293a4287aced8521c3183581fd3884bc99a48db2`, run `52216827133`, attempt 3 remains in progress. PR #114 current head `4eac04e7d867026a17013c15d269e0133c2b0d77`, run `52217276268`, failed (61 passed, 1 failed); the known failing test is SQLite in-memory DB access across TestClient threads. PR #59 recorded current-head workflow `52198303837` succeeded. PR #108 Android CI passed on exact head `6dadd80f0063e7fa82c3e58365791842e1e8a0bb` in run `52216653134`.
- **Remaining dependencies:** Await PR #107 CI completion; PR #114 owner must apply the existing test-fixture diagnosis and rerun CI. Do not duplicate #55/#19. Privacy anonymization needs approved policy and a separately reviewed implementation; ad analytics requires the approved station-auth integration and campaign-target contract. No newly audited task is safe to start without duplicating existing work or bypassing a prerequisite.
- **Physical testing required:** No for this audit. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Commit / PR:** This revision 005 status update on `main`; verify the returned commit SHA and refresh the file after commit.


## Session record — Android Keystore station credential verification (revision 005)

- **Task:** Add Android instrumentation tests for the existing station-specific credential store as a focused verification slice of issue #4.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Implementation committed to a dedicated draft PR; exact-head Android CI is queued, so verification is pending.
- **Completion evidence:** Confirmed no existing Android instrumentation test targeted `DeviceCredentialStore` on the selected integration base. Added tests for encrypted save/load, absence of raw bearer token in SharedPreferences, clearing the ciphertext and Android Keystore key, fail-closed cleanup after corrupted ciphertext, and rejection of blank credentials.
- **Tests performed:** Source review of `DeviceCredentialStore.kt`, Android Gradle test dependencies and existing instrumentation conventions. GitHub Actions workflow triggered for PR #116.
- **Test results:** No local execution is available in this session. Android instrumentation run `52217683752` for exact head `1751cbffc758f0ab821d00a31282dad8358ec702` is queued; no pass is claimed.
- **Remaining dependencies:** Wait for exact-head Android CI. If green, review test output and retain this as a verification slice only. Full issue #4 still requires backend isolation/revocation and migration rollout evidence, plus physical TS58 Android 10 validation before pilot.
- **Physical testing required:** No for automated emulator coverage; physical TS58 validation remains a separate required gate.
- **Files changed:** `android-kiosk/app/src/androidTest/java/com/juiced/payments/security/DeviceCredentialStoreTest.kt`.
- **Git commit / PR:** Commit `1751cbffc758f0ab821d00a31282dad8358ec702`; draft PR #116: https://github.com/jxyspersonal-ux/Juiced-platform/pull/116.
- **Progress impact:** No area or overall percentage increase until CI passes and the test evidence is reviewed. Official overall remains 60.1%.


## Session record — concurrent status commit reconciliation (revision 006)

- **Task:** Reconcile concurrent status-file commits and preserve one monotonically increasing revision sequence.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed.
- **Completion evidence:** Re-fetched canonical `main` status at blob `0c3bc96e30416846a7ab13455cf47fc39175291e`. Two distinct commits followed revision 004: `3c4f52092dfea476e6810ae8e68cadb3c1b0e249` recorded this session's cross-workstream audit, and `59255a55c782b64e6fc267437e6891e067502db2` recorded the Android Keystore credential test PR #116. Both valid records are preserved. The latest file header was still revision 005, so this commit advances the canonical revision to 006 to account for both committed updates.
- **Tests performed:** Re-fetched canonical status and commit history; checked exact-head CI runs for PR #107 and PR #116.
- **Test results:** PR #107 run `52216827133`, attempt 3, remains in progress on head `293a4287aced8521c3183581fd3884bc99a48db2`. PR #116 run `52217683752` remains in progress on head `1751cbffc758f0ab821d00a31282dad8358ec702`. Neither is counted as passed.
- **Remaining dependencies:** Await exact-head CI on #107 and #116. Physical TS58 validation and supplier/controller evidence remain outstanding. No overall completion change is justified.
- **Physical testing required:** No for this synchronization reconciliation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** This revision 006 update on `main`; verify the commit and refreshed status after push.
- **Progress impact:** Overall remains 60.1%; no area completion credit awarded.


## Session record — Android station credential storage review (revision 007)

- **Task:** Perform an independent security review of the Android Keystore credential-store instrumentation tests in PR #116 and report any uncovered fail-closed case.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Review completed; one non-blocking hardening finding submitted to the PR author.
- **Completion evidence:** Reviewed PR #116 exact head `1751cbffc758f0ab821d00a31282dad8358ec702`, its instrumentation test file, and the production `DeviceCredentialStore.kt` implementation on branch `test/android-keystore-station-credential`. The tests cover round-trip encryption, plaintext absence in SharedPreferences, clearing the encrypted material and Keystore alias, malformed ciphertext cleanup, and blank-token rejection. Identified an uncovered partial-record case: `load()` returns immediately if either IV or ciphertext is absent, leaving the other preference and Keystore key in place. Submitted review comment ID `6525647105` requesting cleanup of incomplete pairs and instrumentation coverage for IV-only and ciphertext-only states. No PR branch files were changed.
- **Tests performed:** Read-only source inspection of the exact PR head and credential-store implementation; checked current-head GitHub Actions run `52217683752`.
- **Test results:** Android kiosk build/instrumentation run `52217683752` remains `in_progress` on exact head `1751cbffc758f0ab821d00a31282dad8358ec702`; no CI pass is claimed. This review finding is a code-review observation, not an executed test failure.
- **Remaining dependencies:** PR author should decide whether to address the partial-record cleanup and add both partial-state tests. Await exact-head Android CI. Full issue #4 still requires backend station isolation/revocation, migration rollout evidence, and physical TS58 Android 10 validation.
- **Physical testing required:** No for this source review. Physical battery testing remains NO-GO.
- **Files changed:** No runtime files changed by this review; reviewed `android-kiosk/app/src/androidTest/java/com/juiced/payments/security/DeviceCredentialStoreTest.kt` and `android-kiosk/app/src/main/java/com/juiced/payments/security/DeviceCredentialStore.kt`.
- **Git commit / PR:** Review comment on draft PR #116: https://github.com/jxyspersonal-ux/Juiced-platform/pull/116 (review ID `6525647105`). Status-file update committed separately to `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; PR #116 CI is still pending.


## Session record — PR #114 readiness test fixture repair (revision 008)

- **Task:** Diagnose and repair the exact-head backend CI failure in the active API liveness/readiness PR.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Test-only fix committed to the existing PR branch; exact-head CI queued.
- **Completion evidence:** Inspected PR #114 head `4eac04e7d867026a17013c15d269e0133c2b0d77`, the failing workflow job log, `backend/tests/test_health_readiness.py`, and `backend/app/main.py`. The only failure was the readiness success-path test using a default in-memory SQLite engine across the TestClient worker-thread boundary. The same test file's incomplete-schema case already used `check_same_thread=False` and `StaticPool`.
- **Tests performed:** Read exact workflow run `52217276268` and job log `161474748289`; reviewed test and production route source; changed only the test engine fixture to use the already-established thread-safe in-memory SQLite configuration.
- **Test results:** Prior exact-head run: 61 passed, 1 failed. Fix committed as `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`. New exact-head Backend tests workflow `52217851871` is queued; no pass is claimed.
- **Remaining dependencies:** Await workflow `52217851871`. If it passes, review the full job result; if it fails, inspect the new log before making further changes. PR #114 remains draft.
- **Physical testing required:** No. No production route behavior, payments, hardware, serial access, or deployment changed. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_health_readiness.py` on branch `feat/api-readiness-probes-current`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Test fix commit `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`; existing PR #114. Coordination diagnosis posted as PR comment ID `8138038408`.
- **Progress impact:** No area or overall completion increase until exact-head CI passes and integration is reviewed. Official overall remains 60.1%.


## Session record — exact-head CI refresh and task-ownership audit (revision 009)

- **Task:** Refresh the canonical project status, verify the readiness-test repair on its exact PR head, and reconcile active Android CI and remaining unclaimed work.
- **Responsible area:** Project coordination / cross-workstream verification; backend/API and Android/QA evidence review.
- **Status:** Completed audit. No duplicate implementation branch opened.
- **Completion evidence:** Re-fetched canonical status from `main` at blob SHA `1ab10c4ad7eef62cb37299a1d1f7d1a469d5c69a`; prior record 008 had been committed and the header was revision 008. Reconciled open PRs/issues and current exact-head Actions runs. PR #114 advanced to head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`; PR #116 remains at `1751cbffc758f0ab821d00a31282dad8358ec702`; PR #107 remains at `293a4287aced8521c3183581fd3884bc99a48db2`. PR #116's existing review finding about incomplete IV/ciphertext preference pairs remains outstanding; its author has not yet added a follow-up commit or response.
- **Tests performed:** Refreshed canonical file, open PRs/issues, PR metadata and changed-file patches; fetched exact-head workflow runs and job steps for PRs #114, #116, and #107; reviewed PR #116 review state.
- **Test results:** PR #114 backend run `52217851871` passed on exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`, including backend tests, real HTTP station API smoke test, backend container build, and Docker Compose validation. PR #116 Android run `52217683752` remains in progress after successful APK build and TS58 protocol unit tests; emulator smoke test is running. PR #107 Android run `52216827133` remains in progress after successful APK build and TS58 protocol unit tests; emulator smoke test is running. PR #2 exact head `bf53a11a48f09c5e5ddc5318f8232e5221ecef58` retains backend success and Android workflow skipped; do not report the skipped Android run as a pass.
- **Remaining dependencies:** Await exact-head emulator CI for PRs #116 and #107. PR #116 author should address the partial-record cleanup finding and add IV-only/ciphertext-only instrumentation tests. Issue #49 remains blocked on a reviewed station-authenticated event ingestion and campaign-targeting data contract; do not start a parallel implementation. Render staging service selection/deployment remains subject to explicit operator approval. Other integration workstreams remain covered by active PRs; no separate unclaimed implementation task was selected in this audit.
- **Physical testing required:** No for this audit. Physical battery testing remains NO-GO; no serial writes, battery release, live Stripe charges, production deployment, or staging deployment were performed.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update on `main`; verify commit SHA and resulting file content after update.
- **Progress impact:** No completion increase. Official weighted completion remains 60.1%; physical acceptance remains 0%.


## Session record — PR #107 exact-head Android CI completion (revision 010)

- **Task:** Verify the completed Android emulator/instrumentation workflow for the stacked physical Reader M2 discovery-gate test PR.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Exact-head CI passed; PR remains open/draft and stacked on PR #111.
- **Completion evidence:** Re-fetched canonical status from `main` at blob `85557bd2a04eb00652e552e029df4ed160afa875`, revision 009. Queried workflow run `52216827133` for PR #107 exact head `293a4287aced8521c3183581fd3884bc99a48db2`; the run is completed with conclusion `success`. Inspected all job steps, including TS58 native ABI/debug APK build, protocol unit tests, artifact upload, Android emulator smoke test, instrumentation report upload, and job cleanup; every step completed successfully.
- **Tests performed:** Read exact-head workflow run metadata and job/step results. No physical Bluetooth discovery, Stripe API call, reader connection, live payment, UART access, serial write, or battery release was performed.
- **Test results:** Android workflow `52216827133` passed on exact PR #107 head `293a4287aced8521c3183581fd3884bc99a48db2`. This verifies the test branch on its exact source head; PR #107 remains stacked on PR #111 and is not merged. PR #116 Android run `52217683752` remains in progress on head `1751cbffc758f0ab821d00a31282dad8358ec702`. PR #114 backend run `52217851871` passed on exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`.
- **Remaining dependencies:** PR #116 emulator workflow and the outstanding partial-record cleanup review finding remain. PR #107 still requires review/integration with its base PR #111; no production or physical acceptance claim is made.
- **Physical testing required:** No for emulator CI. Physical Reader M2 connection validation and TS58 battery hardware acceptance remain separate and gated. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update on `main`; verify resulting commit SHA and file content.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; passing stacked CI is evidence for this test slice, not a merged end-to-end feature.


## Session record — privacy dispute-coverage limitation documentation (revision 011)

- **Task:** Document the known limitation in the customer privacy preview: unresolved Stripe disputes cannot currently be detected.
- **Responsible area:** Backend/API; QA & security (privacy workflow).
- **Status:** Completed documentation-only follow-up; draft PR opened and stacked on PR #88, which is itself stacked on PR #78.
- **Completion evidence:** Reviewed the privacy preview implementation and database schema on the PR #78 branch. The schema has payment provider references and payment statuses but no dedicated dispute/chargeback record or dispute-state query. A provider reference or ordinary payment status cannot establish that a dispute is absent or resolved. Updated `docs/CUSTOMER_DATA_RETENTION_AND_PRIVACY.md` to state that limitation, prohibit interpreting `eligible: true` as anonymization authorization while dispute state is not modeled/reconciled, and specify future blocker/test expectations.
- **Tests performed:** Read-only source/schema inspection of `backend/app.py` and the privacy preview implementation; checked the resulting PR metadata and branch commit.
- **Test results:** Documentation-only change; no runtime tests applicable. No dispute behavior is claimed as implemented or verified.
- **Remaining dependencies:** PR #78 and PR #88 require review/merge in stack order. A future backend task must persist/reconcile dispute state and block unresolved disputes before anonymization can be authorized. Approved retention policy, safe identifier replacement, PII handling in free-text/audit metadata, idempotent apply workflow, and recovery controls remain open.
- **Physical testing required:** No. Physical battery testing remains NO-GO.
- **Files changed:** `docs/CUSTOMER_DATA_RETENTION_AND_PRIVACY.md`.
- **Git commit / PR:** Commit `2803306e8c449847080ea10e410e35adb9ea36f3`; draft PR #118: https://github.com/jxyspersonal-ux/Juiced-platform/pull/118 (base `fix/privacy-preview-blocks-unreturned-rentals`, head `docs/privacy-dispute-coverage-gap`).
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; documentation clarifies an existing verification limitation but does not implement dispute tracking or anonymization.


## Session record — owner dashboard dynamic path review (revision 012)

- **Task:** Independently review the active owner-dashboard XSS/safe-DOM hardening PR for remaining dynamic identifier handling gaps.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Review completed; one narrow security-hardening finding submitted to the active PR.
- **Completion evidence:** Inspected PR #84 exact head `493f6c989ab1830564e9c8c45b6dd228cdaff9ac`, changed-file list, complete `backend/dashboard.html`, and `backend/tests/test_dashboard_safe_rendering.py`. Confirmed zero occurrences of `.innerHTML`, `.outerHTML`, `.insertAdjacentHTML`, `document.write`, `eval(`, or `new Function` in the reviewed dashboard. Found `toggleLocation(id)` still concatenates an API-derived location ID directly into `/api/v1/admin/locations/{id}/update`, whereas the adjacent `editLocation(id)` encodes the same identifier. Submitted inline review comment and general review ID `6525657975` requesting `encodeURIComponent(id)` and a regression check that covers every dynamic identifier path call site.
- **Tests performed:** Read-only static scan of dashboard dangerous sinks and inline handlers; inspected the five static regression tests; reviewed exact-head CI availability.
- **Test results:** Static scan found no HTML-string insertion/eval sinks. Existing tests are static source assertions and do not check every dynamic URL construction; browser-level hostile-payload tests remain pending per PR description. No CI pass is claimed for PR #84; no workflow run was returned for the reviewed exact head.
- **Remaining dependencies:** PR #84 author should encode the identifier in `toggleLocation()` and strengthen the test to cover all dynamic path identifiers. Browser-level hostile-payload validation remains desirable before considering the XSS issue fully verified. PR #84 is stacked on PR #42 and must not merge ahead of its base.
- **Physical testing required:** No. Dashboard source review only; no hardware, payment, production, or deployment operation.
- **Files changed:** No runtime files changed by this review; inspected `backend/dashboard.html`, `backend/tests/test_dashboard_safe_rendering.py`, and `docs/DASHBOARD_SAFE_RENDERING.md`.
- **Git commit / PR:** Inline/general review on draft PR #84: https://github.com/jxyspersonal-ux/Juiced-platform/pull/84 (review ID `6525657975`). Status update committed separately to `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; this is a review finding, not an implemented or verified fix.


## Session record — PR #116 partial-record hardening and exact-head CI restart (revision 012)

- **Task:** Recheck the Android Keystore credential-store review finding and follow the PR author's corrective commit through exact-head CI.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Review finding addressed in source and focused tests added; exact-head Android CI is running.
- **Completion evidence:** Re-fetched canonical status from `main` at blob `b4c98b839a605a5479307a987215205982bba8e6`, revision 011, preserving the concurrent privacy-dispute documentation record in PR #118. PR #116 advanced from prior head `1751cbffc758f0ab821d00a31282dad8358ec702` to `5760c8175444507976139f2009b4c79506f13b36`. Inspected the new diff: `DeviceCredentialStore.load()` now treats either missing IV or missing ciphertext as an incomplete record, calls `clear()`, and returns null. Added instrumentation tests for both missing-ciphertext/remaining-IV and missing-IV/remaining-ciphertext cases, asserting preference cleanup and Keystore alias removal. This directly addresses review finding `6525647105`.
- **Tests performed:** Read PR #116 exact current diff, current head metadata, and exact-head Actions runs. The previous run `52217683752` on the superseded head was cancelled while emulator smoke testing; it is not a pass. New run `52218021039` is in progress on the corrected head.
- **Test results:** PR #116 current-head run `52218021039` has started; only Gradle setup was in progress at the latest check, so no test pass is claimed. PR #107 run `52216827133` passed on exact head `293a4287aced8521c3183581fd3884bc99a48db2`, including emulator smoke test and instrumentation report upload. PR #114 run `52217851871` passed on exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`, including backend tests, real HTTP station API smoke test, backend container build and Docker Compose validation.
- **Remaining dependencies:** Await PR #116 run `52218021039` and review its complete job result. PR #107 remains open/draft and stacked on PR #111; PR #116 remains open/draft. Full station credential security still requires backend station isolation/revocation, migration rollout, and physical TS58 Android 10 validation.
- **Physical testing required:** No for source review and emulator CI. No real station credential was provisioned; no Bluetooth reader connection, Stripe API call, live charge, UART access, serial write, battery release, deployment, or physical test occurred. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session; PR #116 source changes were authored by the existing PR owner.
- **Git commit / PR:** Existing PR #116, current head `5760c8175444507976139f2009b4c79506f13b36`; canonical status update on `main`.
- **Progress impact:** No weighted completion increase until exact-head CI completes and the test slice is reviewed. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — customer rental idempotency concurrency and restart tests (revision 013)

- **Task:** Add the remaining backend verification cases for Issue #20 without duplicating the existing migration-parity or cross-station isolation work.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Test-only implementation committed to a dedicated draft PR; exact-head CI has not appeared yet.
- **Completion evidence:** Refreshed Issue #20 and the open PR/branch inventory. Confirmed PR #27 contains only the migration 0007 ORM/DDL parity correction, PR #25 contains only the cross-station idempotency isolation test, and neither contains concurrent duplicate-submission or durable-database restart coverage. Confirmed the active integration implementation uses a unique constraint on (station_did, idempotency_key), catches IntegrityError, and re-reads the winning request. Created branch `test/customer-rental-idempotency-concurrency` from `integration/pricing-webhook-safe`; added two focused API regression tests: simultaneous same-key submissions must both resolve to one rental row, and retry after disposing/recreating the SQLAlchemy engine against the same file-backed SQLite database must return the original rental. Opened draft PR #117.
- **Tests performed:** Reviewed the active FastAPI customer-rental endpoint, ORM model, migration 0007, existing PR #25/#27 changed-file patches, and PR #117's exact changed-file patch. Queried Actions runs for exact head `7ce500aa09675e86a0b051589f52c1b26222a5ca` for both pull_request and push events.
- **Test results:** No local execution was available. GitHub Actions returned no workflow runs for the exact head at the time of this update; CI status is unavailable, not passed. No completion credit is awarded.
- **Remaining dependencies:** Wait for a backend CI run on PR #117's exact head and inspect its result. If concurrency exposes SQLite lock behavior, diagnose the actual failure before changing application retry semantics. Review the test implementation and migration 0007 parity PR #27 together with the station-isolation PR #25 before considering Issue #20 complete. The issue also calls for migration preflight verification and documentation on the integration base; confirm PR #90/#19 coverage satisfies those requirements before closure.
- **Physical testing required:** No. Test-only change; no production database migration, live Stripe charge, deployment, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_customer_rental_idempotency_concurrency.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commit `7ce500aa09675e86a0b051589f52c1b26222a5ca`; draft PR #117: https://github.com/jxyspersonal-ux/Juiced-platform/pull/117.
- **Progress impact:** No area or overall completion increase until exact-head CI passes and the full issue acceptance criteria are reconciled. Official weighted completion remains 60.1%; physical acceptance remains 0%.

## Session record — exact-head CI and security regression refresh (revision 014)

- **Task:** Continue engineering verification across active backend and Android work; update the coordination record with exact-head results and review newly added tests.
- **Responsible area:** Backend & API; Android & kiosk; QA & security; project coordination.
- **Status:** Three prior CI gates completed successfully; two current workstreams remain in progress.
- **Completion evidence:** Re-fetched canonical revision 013 from `main` at blob `9ea29a261a4f96b7b22d6b6b15d9a18b39e78d3e`. Verified PR #114 exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9` and PR #107 exact head `293a4287aced8521c3183581fd3884bc99a48db2`. PR #116 advanced to exact head `5760c8175444507976139f2009b4c79506f13b36`; source review confirms `DeviceCredentialStore.load()` now clears both preference fields and the Keystore alias whenever either IV or ciphertext is absent, and instrumentation tests cover both incomplete-record permutations. PR #117 exact head `7ce500aa09675e86a0b051589f52c1b26222a5ca` adds concurrent same-key submission and durable file-backed database restart tests. Reviewed the active endpoint/model contract: idempotency is station-scoped and backed by a unique constraint on `(station_did, idempotency_key)`; the endpoint re-reads the winning request after an `IntegrityError`.
- **Tests performed:** Queried exact-head GitHub Actions runs and job steps for PRs #114, #107, #116 and #117. Read PR #116 production credential-store source and full instrumentation test file at the current head. Reviewed PR #117 test diff against the active FastAPI endpoint and ORM model.
- **Test results:** PR #114 run `52217851871` passed all backend tests, real HTTP station API smoke test, backend container build, and Docker Compose validation. PR #107 run `52216827133` passed APK build, TS58 protocol unit tests, emulator smoke test, and instrumentation report upload. PR #116 current-head run `52218021039` is in progress at Gradle build/TS58 ABI verification; the superseded run `52217683752` was cancelled and is not counted. PR #117 run `52218004620` completed successfully on exact head `7ce500aa09675e86a0b051589f52c1b26222a5ca`: backend tests, real HTTP station API smoke test, backend container image build, Docker Compose validation and model check all passed. No physical device test is implied by emulator CI.
- **Remaining dependencies:** Await complete exact-head CI on PR #116. PR #117 exact-head CI is green, but issue #20 remains open until PR #25 station-isolation, PR #27 migration parity, and PR #90/#19 migration preflight/documentation are reviewed together. PR #116 still needs physical TS58 Android 10 validation and the broader backend station-isolation/revocation/migration rollout.
- **Physical testing required:** No for these source/CI reviews. No real credential provisioning, Bluetooth reader pairing, Stripe API call, live charge, UART access, serial write, battery release, staging deployment, or production deployment occurred. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session; PR #116 and #117 implementation files were authored on their existing branches by their PR owners.
- **Git commit / PR:** Canonical status revision 014 on `main`; existing PRs #107, #114, #116 and #117.
- **Progress impact:** No weighted area or overall percentage increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — exact-head CI reconciliation and TS58 approval-gate review (revision 014)

- **Task:** Verify newly completed backend/Android CI, review the supplier-approved UART access gate and its operator limitations, and synchronize the canonical progress record.
- **Responsible area:** Project coordination / cross-workstream verification; QA & security.
- **Status:** CI reconciliation completed; TS58 safety review note posted; no runtime code changes made in this session.
- **Completion evidence:** Refreshed canonical revision 013 and open PR inventory. Confirmed PR #114 exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9` and PR #107 exact head `293a4287aced8521c3183581fd3884bc99a48db2`. Reviewed PR #101 source at `safety/ts58-approved-port-probe-gate`, including `Ts58ProbeAuthorization.kt`, `Ts58ReadOnlyAccessProbe.kt`, and the MainActivity confirmation flow. Confirmed the code's authorization object is a traceable operator attestation and does not independently authenticate supplier approval. The UI accepts a reference string and a positive confirmation; actual written supplier approval must still be independently checked by the operator.
- **Tests performed:** Inspected every job step for Backend workflow `52217851871` and Android workflow `52216827133`; reviewed PR #101 changed files and current branch source; refreshed PR #116 exact head and its current workflow run.
- **Test results:** PR #114 backend workflow `52217851871` completed successfully on exact head `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9`; backend tests, real HTTP station API smoke test, container build, and Docker Compose validation all passed. PR #107 Android workflow `52216827133` completed successfully on exact head `293a4287aced8521c3183581fd3884bc99a48db2`; ABI/APK build, protocol unit tests, emulator smoke test, and instrumentation report upload passed. PR #116 current head is `5760c8175444507976139f2009b4c79506f13b36`; workflow `52218021039` remains in progress and is not counted as passed.
- **Review finding / coordination:** Posted PR #101 comment ID `8138080436` clarifying that a typed reference is not proof of written approval and that the operator must verify the supplier's written response identifies the exact UART path and confirms the supplier service can safely be stopped. No UART was opened; no serial bytes were read or written.
- **Remaining dependencies:** Await PR #116 exact-head CI and review the final instrumentation results. PR #101/#102/#105/#108 remain a stacked TS58 chain; preserve the exact base relationships and do not treat individual CI passes as integrated hardware readiness. Actual supplier written approval and physical port mapping are still absent from verified evidence. No independent campaign analytics implementation was started because PR #83's contract explicitly blocks ingestion until station-authentication work in issue #4 is merged/reviewed and PR #99 remains active.
- **Physical testing required:** No for this source review. Physical battery dispense/return remains NO-GO. No live Stripe charge, production deployment, serial access, hardware dispatch, or battery release was performed.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session.
- **Git commit / PR:** Review comment on PR #101 (ID `8138080436`); canonical status commit recorded separately on `main`.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #117 exact-head backend CI verification (revision 015)

- **Task:** Verify the exact-head CI result for concurrent and restart-safe customer rental idempotency tests.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Exact-head automated validation completed successfully; PR remains draft/open and Issue #20 is not yet complete.
- **Completion evidence:** Re-fetched canonical status revision 014 and PR #117 metadata. Confirmed exact head `7ce500aa09675e86a0b051589f52c1b26222a5ca`. Inspected the complete Actions job result, not merely the workflow summary.
- **Tests performed:** GitHub Actions run `52218004620` job and step inspection.
- **Test results:** All steps passed: backend tests, real HTTP station API smoke test, backend container image build, Docker Compose validation, and Compose model check. This validates the two new tests on this branch head. It does not validate a production database migration or physical station.
- **Remaining dependencies:** Review/merge order and compatibility for PR #25 station isolation and PR #27 migration 0007 parity; confirm PR #90/#19 satisfy existing-database preflight/documentation requirements; then reconcile the full Issue #20 acceptance criteria before closure. No production migration or deployment.
- **Physical testing required:** No for these backend tests. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this synchronization update; PR #117 test file remains `backend/tests/test_customer_rental_idempotency_concurrency.py`.
- **Git commit / PR:** PR #117 exact head `7ce500aa09675e86a0b051589f52c1b26222a5ca`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/117. Canonical status update committed on `main`.
- **Progress impact:** No overall percentage increase; test-only coverage is verified but migration parity and integration review remain. Official weighted completion remains 60.1%.

## Session record — customer-rental migration preflight added to PR #117 (revision 016)

- **Task:** Close the remaining Issue #20 migration-readiness gap by adding a read-only preflight for the customer-rental idempotency schema.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Preflight implementation, tests, and runbook update committed to the existing draft PR #117; exact-head CI is pending.
- **Completion evidence:** Reviewed PR #90's changed files and README patch. Its migration preflight checks `device_credentials` only, so it does not satisfy Issue #20's requirement to verify `customer_rental_requests` before enabling customer rental creation. Added `backend/scripts/check_customer_rental_idempotency_migration.py`, which checks the required table/columns, the station-scoped unique constraint (or equivalent unique index), and both lookup indexes without creating or changing schema. Added four tests for missing table, valid schema, missing uniqueness, and missing lookup index. Updated `backend/README.md` with the exact preflight command and fail-closed rollout requirement. Expanded PR #117's title/body to cover the complete Issue #20 test/preflight slice.
- **Tests performed:** Read back and reviewed the committed script and test files; verified PR #117 now changes only the backend README, the preflight script, and the two focused test files. Queried exact-head Actions for commit `882419bfead9cbd90df1bffabbfc7888a42247bb`.
- **Test results:** Earlier commit `7ce500aa09675e86a0b051589f52c1b26222a5ca` passed backend CI run `52218004620`, including backend tests, real HTTP station API smoke test, container build, and Docker Compose checks. New exact-head workflow `52218204416` is pending; the additional preflight tests are not yet verified. No local execution is claimed.
- **Remaining dependencies:** Await and inspect workflow `52218204416` on exact head `882419bfead9cbd90df1bffabbfc7888a42247bb`. If it passes, reconcile PR #117 with PR #25 (station isolation) and PR #27 (migration 0007 parity), verify the actual migration 0007 DDL against this preflight, and review the stack before considering Issue #20 complete. Do not apply the migration to any deployed database as part of this work.
- **Physical testing required:** No. Documentation/preflight/tests only. No production database migration, live Stripe charge, deployment, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/scripts/check_customer_rental_idempotency_migration.py`, `backend/tests/test_customer_rental_idempotency_migration_preflight.py`, and `backend/README.md` on `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Final code commit `882419bfead9cbd90df1bffabbfc7888a42247bb`; draft PR #117: https://github.com/jxyspersonal-ux/Juiced-platform/pull/117.
- **Progress impact:** No weighted completion increase until the latest exact-head CI passes and PRs are reviewed/merged in dependency order. Official weighted completion remains 60.1%; physical acceptance remains 0%.


## Session record — SQLite backup retention safety review (revision 017)

- **Task:** Independently review the active SQLite backup/restore implementation for accidental deletion or source-database mutation risks.
- **Responsible area:** Backend & API; QA & security; deployment reliability.
- **Status:** Review completed; additional safety finding submitted to PR #64.
- **Completion evidence:** Inspected PR #64 exact head `00c9fdcab0996640da06bf705fde24fae38d1ad9`, complete `backend/backup.py`, backup tests, README operating procedure, and exact-head workflow `52198736967`. Found the retention loop at `backend/backup.py:52-53` deletes all files matching `juiced-*.sqlite3` beyond the retention count, while the documented tool-generated naming format is narrower (`juiced-YYYYMMDDTHHMMSSZ-<8 hex>.sqlite3`). An unrelated operator-managed file with the same broad prefix could therefore be deleted. Also confirmed the initial SQLite online-copy phase at lines 40-42 is outside the cleanup exception handler; a copy failure can leave a temporary `.sqlite3.tmp` artifact.
- **Tests performed:** Read-only source and test inspection; reviewed exact-head GitHub Actions workflow status.
- **Test results:** Exact-head workflow `52198736967` completed successfully. Existing tests cover normal backup/restore, existing-target refusal, corrupt backup, persistent-volume guard, manifest checksum tampering, modified backup file, missing manifest, Render environment detection, and development behavior. No test currently asserts that unrelated prefix-matching files survive retention or that a failed online copy removes its temp file. No new tests were executed in this review.
- **Remaining dependencies:** PR #64 author should restrict retention candidates to the exact generated filename format (preferably also requiring a valid matching sidecar), add a regression test preserving unrelated prefix-matching files, and include the online-copy operation in the temp-cleanup scope with a failure-injection test. Restore still must remain non-destructive; no production restore or live database replacement.
- **Physical testing required:** No. This is backup utility source review only. Physical battery testing remains NO-GO.
- **Files changed:** No runtime files changed by this review; inspected `backend/backup.py`, `backend/tests/test_backup.py`, `backend/app.py`, and `backend/README.md`.
- **Git commit / PR:** Review comment ID `6525667647` on draft PR #64: https://github.com/jxyspersonal-ux/Juiced-platform/pull/64. Canonical status update committed separately to `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; this is a review finding, not an implemented or verified fix.

## Session record — PR #117 preflight nullability review (revision 018)

- **Task:** Review the newly added customer-rental idempotency migration preflight for false-ready cases before the updated CI run completes.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Non-blocking schema-hardening review comment submitted to the active PR.
- **Completion evidence:** Re-fetched canonical revision 017 from `main`. Re-read PR #117 current exact head `882419bfead9cbd90df1bffabbfc7888a42247bb`, including its full patch. The new read-only preflight verifies table presence, required column names, station/idempotency uniqueness and named lookup indexes. Identified one false-ready case: required columns are checked for presence but not NOT NULL semantics. A schema with nullable `station_did` or `idempotency_key` and a unique constraint can pass, although PostgreSQL unique constraints permit multiple NULL values and the ORM/migration define these fields as NOT NULL. Submitted non-blocking review ID `6525669025` requesting nullability checks for the required columns and a regression test.
- **Tests performed:** Read-only PR diff/source review and exact-head workflow lookup. The previous PR #117 head `7ce500aa09675e86a0b051589f52c1b26222a5ca` passed backend CI, but the updated head `882419bfead9cbd90df1bffabbfc7888a42247bb` has a new backend run `52218204416` pending; no pass is claimed for the new head.
- **Test results:** No tests executed locally. The review finding is a schema-contract gap, not an observed CI failure.
- **Remaining dependencies:** PR #117 author should address or explicitly disposition the nullability finding; await run `52218204416` on the exact updated head. PR #116 Android emulator smoke test remains in progress on head `5760c8175444507976139f2009b4c79506f13b36`. Issue #20 remains open until migration PR #27, station isolation PR #25, concurrency/restart tests and migration preflight are reviewed together.
- **Physical testing required:** No. No deployed database migration, production deployment, Stripe call, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session; PR #117 implementation was authored on its existing branch by the PR owner.
- **Git commit / PR:** Review ID `6525669025` on draft PR #117; canonical status revision 018 on `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — independent review of location revenue fan-out fix (revision 019)

- **Task:** Identify a safe unclaimed backend task, verify task ownership, and independently review the existing fix for Issue #32.
- **Responsible area:** Backend & API; dashboard reporting; QA & security.
- **Status:** Task ownership check completed; independent acceptance gap reported to the existing PR owner. No duplicate implementation branch or competing PR created.
- **Completion evidence:** Refreshed repository state, canonical status, open PRs/issues, and branches. Attempted to create `fix/location-revenue-join-fanout` from current `main`, but GitHub reported that the reference already exists; subsequent inspection confirmed PR #38 already owns Issue #32. Reviewed PR #38 exact head `63be0b1ff52d0fa8f0cdc99c1bc028a865ab5199`. Its `/api/v1/admin/locations` query correctly pre-aggregates machine, bank, and rental counts independently to prevent bank-join fan-out. However, `/api/v1/admin/reports` is unchanged and continues to construct the location/machine/rental join directly; the new regression test covers only `/api/v1/admin/locations`. Issue #32 explicitly requires both location summary endpoints to use the same pre-aggregated rental-per-machine/location source. The current reports query does not presently join banks, so this is an acceptance/consistency gap, not a claim of existing duplicate revenue in that query.
- **Tests performed:** Re-read canonical status before update; checked latest main ref, active PRs/issues/branches; inspected PR #38 diff and issue #32 acceptance criteria; confirmed no Actions run was visible for PR #38's exact head at review time.
- **Test results:** No tests were run by this review. No exact-head CI result was visible for PR #38. Review finding posted as PR conversation comment ID `8138111745`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/38.
- **Remaining dependencies:** PR #38 owner should refactor the qualifying rental rollup into a shared CTE or equivalent reusable source for both `/api/v1/admin/locations` and `/api/v1/admin/reports`, preserve the optional report date filter, and add report endpoint regression coverage for multiple banks/machines, a second location, and non-revenue statuses. Await exact-head CI after the change. No parallel implementation was started because the existing branch owns the task.
- **Physical testing required:** No. Read-only SQL/reporting review only; no payment, database migration, deployment, hardware, serial, or battery operations. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138111745` on PR #38; canonical status update committed to `main`, revision 019.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; this is an acceptance review finding, not a completed or verified implementation.


## Session record — public rental rate-limit abuse-resistance review (revision 020)

- **Task:** Independently review the active public rental rate-limiting implementation for abuse paths that could undermine storage safety.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Review completed; one additional security finding submitted to PR #72.
- **Completion evidence:** Inspected PR #72 exact head `52749a539bd1099784e98da4b8a816036d79c9af`, `backend/app/rate_limit.py`, the customer rental route in `backend/app/main.py`, migration `0009_public_rental_rate_limits.sql`, and rate-limit tests. Confirmed idempotency lookup happens before the rate limiter, so matching retries return the original rental without consuming a new bucket. Found a high-cardinality storage growth path: the limiter upserts a per-client HMAC bucket on every request before/alongside the station bucket, including requests after the station-wide limit is exceeded. Distinct source IPs can therefore create unbounded unique client rows in retained windows while requests are rejected. Submitted review comment ID `6525671553` requesting station-first enforcement/short-circuiting and a regression test that checks table growth after the station cap.
- **Tests performed:** Read-only review of endpoint control flow, rate-limit implementation, migration and test cases.
- **Test results:** Existing tests cover spoofed forwarded headers, trusted-proxy parsing, client and station limits, Retry-After, idempotent retry, and concurrent upserts. No existing test exercises many distinct client IPs after the station cap. No new tests executed; PR #72 remains draft and no CI pass is claimed in this review.
- **Remaining dependencies:** PR #72 author should assess the cardinality issue and add a regression test. Preserve transaction correctness, station scope, and idempotent retry behavior. Confirm migration 0009 is included in the canonical migration sequence before any staging deployment.
- **Physical testing required:** No. This is backend source review only. Physical battery testing remains NO-GO.
- **Files changed:** No runtime files changed by this review; inspected `backend/app/rate_limit.py`, `backend/app/main.py`, `backend/app/models.py`, `backend/migrations/0009_public_rental_rate_limits.sql`, and `backend/tests/test_rate_limit.py`.
- **Git commit / PR:** Review comment ID `6525671553` on draft PR #72: https://github.com/jxyspersonal-ux/Juiced-platform/pull/72. Canonical status update committed separately to `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; this is a review finding, not an implemented or verified fix.


## Session record — PR #117 migration-preflight semantic index review (revision 021)

- **Task:** Independently review the new customer-rental migration preflight and reconcile its schema expectations with the existing migration 0007 DDL.
- **Responsible area:** Backend & API; QA & security; database migration readiness.
- **Status:** Review finding submitted to the existing draft PR; no duplicate branch or database mutation.
- **Completion evidence:** Re-fetched canonical status from `main` at blob `7bc21eba29757088763cc1e1fec55e6d5a201028`, revision 017. Inspected PR #117 exact head `882419bfead9cbd90df1bffabbfc7888a42247bb`, its preflight script/tests/README, and PR #27's migration 0007 DDL at head `432272dacf07b5f70129a89d454a29acd2828914`. Confirmed the preflight's expected station/idempotency unique constraint and lookup index names align with the migration. Identified a semantic validation gap: the script checks lookup-index names only, not that the station index actually indexes `station_did` and the rental index actually indexes `rental_id`; a wrongly defined same-name index would pass readiness.
- **Tests performed:** Read-only comparison of PR #117 preflight and regression tests against PR #27 migration 0007 SQL; checked PR #117 exact-head workflow run `52218204416` and PR #116 run `52218021039`.
- **Test results:** PR #117 run `52218204416` is in progress on exact head `882419bfead9cbd90df1bffabbfc7888a42247bb`; Python setup was in progress at last check. PR #116 run `52218021039` remains in progress on exact head `5760c8175444507976139f2009b4c79506f13b36`, with Android emulator smoke test in progress. No new test pass is claimed in this review.
- **Review finding:** Submitted review ID `6525670166` on PR #117, requesting per-index column validation and a regression test where expected index names point to incorrect columns. This is a review-only change; no code was altered.
- **Remaining dependencies:** Await PR #117 exact-head CI and resolution of the semantic index-validation comment. Review PR #25 station-isolation and PR #27 migration-parity branches together with the full issue #20 criteria before closure. PR #116 exact-head Android CI remains pending. PR #84's previously reported unencoded `toggleLocation(id)` URL path remains unaddressed on its current head; do not duplicate the existing review thread.
- **Physical testing required:** No. No database migration or preflight against a deployed database, no production/staging deployment, no Stripe payment, no UART access, no serial write, and no battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session.
- **Git commit / PR:** Review comment on PR #117 (ID `6525670166`); canonical status update committed separately to `main`.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — Stripe adjustment ledger dispute-state contract review (revision 22)

- **Task:** Review the current Stripe adjustment-ledger foundation against issue #95 and the privacy-preview dispute-blocker dependency.
- **Responsible area:** Payments & Stripe; Backend/API; QA & security.
- **Status:** Source review completed; one non-blocking design review comment posted on the existing foundation PR. No duplicate implementation branch opened.
- **Completion evidence:** Refreshed canonical revision 021, PR inventory, issue #95, PR #97 metadata and exact head `819c93f1ff869e584c4ef037b277fd52a75ab158`, and PR #76 dependency metadata. Inspected PR #97's SQLAlchemy models, migration 0009 and SQLite tests. The foundation defines a generic `financial_state` string and separate `processing_status`, but does not yet define a normalized dispute lifecycle contract that downstream privacy eligibility can safely consume. PR #97 explicitly labels itself foundation-only and lists authoritative dispute transitions as future work.
- **Tests performed:** Read-only patch review of PR #97; inspected PR #76's settlement provenance implementation and migration 0008; fetched exact-head Actions runs for PR #97.
- **Test results:** PR #97 head workflow run `52210134435` completed successfully. This only validates the foundation tests on that SHA; it does not validate dispute lifecycle processing, event ordering, BalanceTransaction reconciliation for adjustments, or privacy blockers. No code/runtime tests were run by this review.
- **Review action:** Posted a non-blocking COMMENT review on PR #97 (review ID `6525670038`) asking the implementation follow-up to define explicit normalized dispute states, distinguish dispute resolution from settlement/processing status, map Stripe states, and test transitions/out-of-order delivery before privacy-preview integration.
- **Remaining dependencies:** Implement and test the authoritative dispute lifecycle in the issue #95 follow-up; verify Stripe object provenance and adjustment BalanceTransactions; make privacy-preview eligibility consume only explicit, reconciled dispute state and fail closed when unknown. PR #97 remains draft/open and stacked on PR #76.
- **Physical testing required:** No. No live Stripe calls, refunds, transfers, payouts, production deployment, hardware commands, serial writes, or battery release occurred. Physical battery testing remains NO-GO.
- **Files changed:** No runtime files changed by this review; inspected PR #97 model, migration and test files, plus PR #76 settlement source/migration/tests.
- **Git commit / PR:** Review ID `6525670038` on draft PR #97: https://github.com/jxyspersonal-ux/Juiced-platform/pull/97. Canonical status revision 22 committed separately to `main`.
- **Progress impact:** No area or overall completion increase. Official overall remains 60.1%; this is a design review finding, not an implemented or verified dispute workflow.

## Session record — Android customer rental UI instrumentation coverage (revision 021)

- **Task:** Add focused Android instrumentation coverage for the customer-facing server-priced rental catalog and checkout flow, satisfying open Issue #62.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Implementation submitted in draft PR #119; exact-head Android CI is running. Not complete or verified until CI and review pass.
- **Completion evidence:** Refreshed the canonical status and latest main state before work; confirmed Issue #62 was open and no existing PR implemented its customer UI acceptance criteria. Reviewed the active customer flow in MainActivity.kt, JuicedApi.kt, existing smoke/integration tests, and Android test dependencies on integration/pricing-webhook-safe. Created branch test/android-customer-rental-ui from that exact integration branch and committed CustomerRentalUiTest.kt at 102f977605be4764395d0b549a75700b8c741326. Opened draft PR #119: https://github.com/jxyspersonal-ux/Juiced-platform/pull/119.
- **Tests performed:** Source-level review of the test implementation and PR diff; fetched the exact-head workflow run 52218329108.
- **Test results:** Android CI run 52218329108 started on exact head 102f977605be4764395d0b549a75700b8c741326; at the last check Gradle setup was in progress. No compile, emulator, or instrumentation pass is claimed. Test cases cover server plan display, selected plan ID without client price, empty/malformed catalog, catalog HTTP failure, disabled controls during request, and retry reuse of the same rental ID/idempotency key.
- **Review notes:** A separate read-only review of dashboard hardening PR #84 confirmed the existing review thread already reports the remaining unencoded toggleLocation(id) path. No duplicate comment or branch was created.
- **Remaining dependencies:** Resolve any Kotlin compile/test failures from exact-head CI; verify emulator instrumentation reports and review PR #119. PR #116 Android Keystore test CI remains separately in progress. Do not close Issue #62 until the exact acceptance criteria pass on CI.
- **Physical testing required:** No for this test implementation; it uses a disposable local HTTPS MockWebServer and test-only credentials. No live Stripe, production API/database, real station credential, UART, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** android-kiosk/app/src/androidTest/java/com/juiced/payments/CustomerRentalUiTest.kt on the PR branch; JUICED_PROJECT_STATUS.md on main.
- **Git commit / PR:** Implementation commit 102f977605be4764395d0b549a75700b8c741326; draft PR #119. Canonical status update revision 021 committed separately.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; implementation is awaiting exact-head verification.
- **Timestamp reconciliation:** The canonical revision 020 header reported 03:45 UTC, later than the current time source reading 03:38:53 UTC. This update records the current time-source minute and explicitly flags the prior timestamp anomaly; no project progress is inferred from the clock discrepancy.

## Session record — campaign schedule legacy-row compatibility review (revision 023)

- **Task:** Independently review the active campaign timestamp normalization change for complete Issue #44 acceptance.
- **Responsible area:** Backend & API; dashboard/advertising; QA & security.
- **Status:** Review completed; compatibility gap reported on the existing PR. No duplicate branch or implementation was created.
- **Completion evidence:** Confirmed PR #53 is the existing owner for Issue #44 and reviewed its exact diff. The new `normalize_campaign_timestamp` parser correctly requires timezone-aware ISO-8601 input and stores new values normalized to UTC. However, the existing kiosk-serving query `/api/v1/kiosk/ads` and ad-event eligibility handler still compare stored timestamp strings lexicographically against `now()`. The PR does not add a migration or read-time normalization for campaigns persisted before the change. Existing offset-bearing values can therefore retain the original chronology bug after deployment. The PR also lacks exact start/end boundary tests.
- **Tests performed:** Refreshed canonical status, current PR #53 metadata/diff, open PR/branch ownership, and current main-branch kiosk/ad-event SQL. Checked Actions runs; no workflow run was visible for PR #53 at its exact head during review.
- **Test results:** No tests executed by this read-only review; no CI pass claimed. Review note posted as PR conversation comment ID `8138132080`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/53.
- **Remaining dependencies:** PR #53 owner should add read-time parsing/UTC comparison or a separately reviewed data migration for legacy campaign rows, cover kiosk serving and ad-event eligibility for pre-existing offset timestamps, and test exact start/end boundaries. Then run backend CI on the exact updated head.
- **Physical testing required:** No. Scheduling logic review only; no payment, deployment, serial, hardware, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138132080` on PR #53; canonical status update on `main`, revision 023.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; this is a review finding, not an implemented or verified fix.

## Session record — customer idempotency preflight fail-closed hardening (revision 024)

- **Task:** Implement outstanding review fixes in PR #117's read-only customer-rental migration preflight.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Code and regression tests committed to the existing PR branch; exact-head CI pending.
- **Completion evidence:** Re-fetched canonical revision 023 from `main`. Confirmed PR #117 remained open on head `882419bfead9cbd90df1bffabbfc7888a42247bb` before editing. Updated `backend/scripts/check_customer_rental_idempotency_migration.py` to fail closed when any required column is nullable and to verify each named lookup index actually covers its expected column(s), rather than checking names alone. Added regression tests for nullable `station_did` and expected index names attached to the wrong columns. Changes committed sequentially to the existing branch; new head is `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`.
- **Tests performed:** Re-read the updated script and full preflight test file from the branch. Queried exact-head Actions state for `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`; pull_request run `52218431119` is pending. Earlier PR #117 head `7ce500aa09675e86a0b051589f52c1b26222a5ca` passed all backend workflow steps but does not validate the added preflight hardening.
- **Test results:** No local test execution claimed. Exact-head run `52218431119` is pending; do not count the preflight hardening as CI-verified until it completes.
- **Remaining dependencies:** Await PR #117 run `52218431119`; inspect any failure before further edits. PR #116 Android run `52218021039` remains on emulator smoke test at latest check. Issue #20 still requires review/integration of migration PR #27 and station-isolation PR #25, and the full acceptance checklist before closure.
- **Physical testing required:** No. No database migration was applied, no staging/production deployment, Stripe request/charge, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/scripts/check_customer_rental_idempotency_migration.py` and `backend/tests/test_customer_rental_idempotency_migration_preflight.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commits `c745b94b7007307446fc5d26b4179b804dd1025d` and `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`; existing draft PR #117.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — PR #117 migration-preflight regression-test review (revision 024)

- **Task:** Re-review the current customer-rental idempotency migration preflight patch after earlier schema-hardening findings.
- **Responsible area:** Backend & API; QA & security; database migration readiness.
- **Status:** Review completed; one stale review comment corrected after confirming the latest patch includes the requested regression tests.
- **Completion evidence:** Re-fetched canonical status revision 023 and PR #117. The current PR head is `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`. The implementation now rejects nullable required columns and validates lookup-index name-to-column mappings. The current test patch includes `test_preflight_rejects_nullable_station_idempotency_columns` and `test_preflight_rejects_lookup_indexes_with_wrong_columns`, alongside missing-table, uniqueness, and missing-index cases. An earlier comment claiming these two regression tests were absent was based on a stale/truncated patch view; a correction was posted in PR conversation comment `8138139900` asking the author to disregard that stale request.
- **Tests performed:** Read-only inspection of the latest PR #117 diff and review timeline; fetched GitHub Actions runs for exact head `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`.
- **Test results:** Backend workflow `52218431119` is queued on the exact current head. No pass is claimed and no tests were run locally. PR #117 remains draft/open. Companion migration-parity PR #27 and station-isolation PR #25 still require their own exact-head review and CI reconciliation before Issue #20 can be considered complete.
- **Remaining dependencies:** Await exact-head workflow `52218431119`; review the current heads and migration/ORM parity of PR #27 and station-isolation coverage in PR #25; reconcile the full Issue #20 acceptance criteria before closure. Do not apply migration 0007 to a deployed database as part of this task.
- **Physical testing required:** No. Review and CI observation only. No database mutation, deployment, Stripe call, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review correction comment `8138139900` on draft PR #117; canonical status update committed to `main`, revision 024.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #64 backup-retention fix and failure-injection CI diagnosis (revision 022)

- **Task:** Re-review the active SQLite backup/restore PR after the author responded to prior retention-safety findings, and diagnose the new exact-head CI failure.
- **Responsible area:** Backend & API; QA & security; deployment reliability.
- **Status:** Prior source-safety findings appear addressed; exact-head CI exposed a failure in the new test's fault-injection setup. Review finding submitted; no branch code changed.
- **Completion evidence:** Refreshed canonical status from `main` at blob `f0f62de0c3d436d164a783b875897e8ff6322ae3`, revision 021. PR #64 advanced to head `a3014a6502126b2c55998e70044a51ecf0ff705f`. Re-read `backend/backup.py` and `backend/tests/test_backup.py`. The retention loop now restricts candidates to the exact generated timestamp/8-hex filename pattern and requires a valid matching manifest; a regression test confirms unrelated `juiced-important.sqlite3` survives. The online copy operation is now inside the cleanup try/except, with a failure-injection test added.
- **Tests performed:** Inspected exact-head workflow `52218420890`, job `161478390300`, and full job log. Reviewed the new failure-injection test and its mocked sqlite3 connection behavior.
- **Test results:** On exact head `a3014a6502126b2c55998e70044a51ecf0ff705f`, 10 backup tests passed and one failed. The retention preservation test passed. The new failure-injection test errored because it substitutes a non-`sqlite3.Connection` object as the backup destination; SQLite's C API rejects it with `TypeError: backup() argument 'target' must be sqlite3.Connection` before the intended injected failure occurs. Submitted review ID `6525678810` recommending patching `backup._ro` to inject a failing source connection while keeping the destination connection real. No test pass is claimed for this exact head.
- **Remaining dependencies:** PR #64 author should correct the failure-injection fixture and rerun exact-head CI. Recheck whether the original retention review thread can be resolved after the corrected tests pass. PR #117 current-head backend workflow `52218204416` remains in progress on `882419bfead9cbd90df1bffabbfc7888a42247bb`; PR #116 Android workflow `52218021039` remains in progress on `5760c8175444507976139f2009b4c79506f13b36`. PR #117 also has the separate semantic index-validation review finding from this session.
- **Physical testing required:** No. Backup/restore source and CI review only. No production restore, database replacement, staging deployment, payment, serial access, or hardware operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session; PR #64 source changes were authored by the existing PR owner.
- **Git commit / PR:** Review ID `6525678810` on PR #64; canonical status update committed separately to `main`.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — maintenance/support status-transition concurrency review (revision 023)

- **Task:** Independently review the maintenance and support workflow transition implementation in PR #74.
- **Responsible area:** Backend & API; dashboard/business operations; QA & security.
- **Status:** Review completed; concurrency and verification gaps reported on the existing PR. No duplicate implementation branch or runtime code change created.
- **Completion evidence:** Confirmed PR #74 is the existing active implementation for the maintenance/support queue and reviewed its exact diff against `main`. The new handlers read the current status, validate an allowed transition in application code, and then update by record ID only. The update does not include the previously read status in its predicate, so concurrent operator requests can both validate against the same old state and then overwrite each other while both writing audit events. The PR adds transition rules and dashboard controls but does not add regression tests for the transition graph.
- **Tests performed:** Read-only inspection of PR #74's patch, current legacy API maintenance/support handlers, and dashboard status-control JavaScript. No test execution or workflow success was claimed.
- **Test results:** No tests executed by this review. Review note posted as PR conversation comment ID `8138144870`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/74.
- **Remaining dependencies:** PR #74 owner should make transitions atomic with a conditional update on both record ID and previously read status, check affected-row count, and add tests for competing transitions plus allowed/blocked transition matrix and terminal states. Run backend workflow on exact updated head.
- **Physical testing required:** No. Read-only API/UI workflow review; no payment, deployment, serial, hardware, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138144870` on PR #74; canonical status update on `main`, revision 023.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; this is a review finding, not an implemented or verified fix.



## Session record — kiosk accessibility timed-ad focus review (revision 024)

- **Task:** Review the accessibility implementation for keyboard/screen-reader focus stability during automatic campaign rotation.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Review completed; one accessibility acceptance gap reported on the existing PR #65. No duplicate branch or runtime code change created.
- **Completion evidence:** Re-fetched canonical status revision 023 from `main`. Reviewed PR #65 exact head `61140e74c77e55eb86f40ce557b66d6b0b25f906`, its kiosk HTML changes, regression tests, manual checklist, and exact-head Actions workflow. The zoom, selection semantics, live regions, keyboard focus styling, native video controls, alternative text, and reduced-motion behavior are implemented. However, the ad timer still calls `showNext()` while focus may be inside the ad panel; that function removes the active `[data-ad-media]` node and changes the external link's target/accessible name. Keyboard focus on native video controls or an ad link can therefore be lost during rotation, conflicting with Issue #48's focus-stability requirement.
- **Tests performed:** Reviewed the full PR diff and exact-head workflow run `52200615246`.
- **Test results:** Kiosk accessibility regression workflow `52200615246` completed successfully on exact PR #65 head `61140e74c77e55eb86f40ce557b66d6b0b25f906`. This is source-level regression CI; it does not replace browser/axe checks, actual keyboard/screen-reader testing, 200% zoom, or physical TS58 review.
- **Review finding:** Submitted COMMENT review `6525679339` on PR #65, requesting that timed rotation pause/defer while the ad panel matches `:focus-within`, resume after focus leaves, and include a regression test for focus inside media at rotation time.
- **Remaining dependencies:** PR #65 owner should address the focus-loss finding and add a regression test. Complete the documented manual browser/TS58 checklist, including zoom, keyboard, screen reader, contrast, and ad focus behavior, before production acceptance.
- **Physical testing required:** Yes for final accessibility acceptance on the actual TS58; no physical battery operation is required for this review. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only; reviewed `backend/kiosk.html`, `backend/tests/test_kiosk_accessibility.py`, `backend/tests/test_flow.py`, and `backend/KIOSK_ACCESSIBILITY.md`.
- **Git commit / PR:** PR #65 exact head `61140e74c77e55eb86f40ce557b66d6b0b25f906`; workflow `52200615246`; review `6525679339`. Canonical status update committed to `main`.
- **Progress impact:** No weighted completion increase. Automated source checks pass, but focus stability and manual accessibility acceptance remain outstanding. Official overall remains 60.1%; physical battery acceptance remains 0%.


## Session record — PR #64 backup retention and failed-copy cleanup (revision 025)

- **Task:** Fix two concrete backup-safety defects identified in review of the existing SQLite backup/restore PR.
- **Responsible area:** QA & security; Backend & API / operational recovery.
- **Status:** Code and regression tests committed to the existing PR #64 branch; exact-head workflow passed.
- **Completion evidence:** Re-read PR #64 current head and review findings. Changed retention selection from broad `juiced-*.sqlite3` matching to the exact generated timestamp/random-suffix filename pattern and require a matching valid sidecar manifest before a file is eligible for retention deletion. Moved SQLite online backup copying into the same exception cleanup scope as verification/manifest creation, so a failed copy removes partial temporary artifacts. Added regression tests proving unrelated `juiced-important.sqlite3` survives retention and injected online-copy failure leaves no `.tmp` or partial database file.
- **Tests performed:** Inspected current PR #64 source, tests, workflow and prior review comments; queried exact-head GitHub Actions and inspected all job steps and decoded failure log from the first attempt.
- **Test results:** First attempt run `52218415109` failed because the injected fake object was not a real SQLite connection; corrected the test to use a sqlite3.Connection subclass that raises from the source backup method. Final head `a3014a6502126b2c55998e70044a51ecf0ff705f` workflow run `52218474991` passed the full `python -m unittest backend.tests.test_backup -v` step. All 11 backup/restore tests passed. No production backup or restore was run.
- **Remaining dependencies:** PR #64 remains open and reports `mergeable=false` against `main`; review the complete diff and reconcile its base before merging. No production restore, live database replacement, or automatic backup scheduling was performed.
- **Physical testing required:** No. Operational backup utility code/tests only. Physical battery testing remains NO-GO.
- **Files changed:** `backend/backup.py`; `backend/tests/test_backup.py`; `JUICED_PROJECT_STATUS.md`.
- **Git commit / PR:** Commits `78d9fe442045058b637d97210c3666b734fb3561`, `9777df6e8c7145d4cf3d89aa6764eafcecef9c5e`, `4d6a3065ec1ca4e1a188a2ad71b29fd9df978818`, and final test fix `53b2ead31543a69bb07b2c3cb6ddc3c51378758c` on existing PR #64: https://github.com/jxyspersonal-ux/Juiced-platform/pull/64.
- **Progress impact:** No weighted overall increase. This PR remains unmerged; CI verifies the branch tests but does not prove a production backup/restore rehearsal. Official overall remains 60.1%.

## Session record — customer checkout instrumentation refinement and exact-head CI (revision 025)

- **Task:** Refine the Android customer rental UI tests to isolate queued HTTPS mock requests and verify the exact latest PR head.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Draft PR #119 updated; Android CI running on the latest commit.
- **Completion evidence:** Reviewed the first PR diff and identified a test-harness issue before CI completion: the MockWebServer queue includes the station-identity and catalog GET requests before the expected rental POST. Updated the test helper to consume and assert the identity and catalog requests explicitly, so the POST assertions and no-request assertions measure the intended request. Latest PR head is b9e2034fc246d35ffe6c50214361b68497bdea9d. PR: https://github.com/jxyspersonal-ux/Juiced-platform/pull/119.
- **Tests performed:** Re-inspected all test request/response sequences and confirmed every catalog-loading test consumes the GET before asserting a subsequent POST is absent or present. Fetched exact-head Android workflow run 52218485681.
- **Test results:** Workflow 52218485681 is in progress on exact head b9e2034fc246d35ffe6c50214361b68497bdea9d; job has started but build/test steps have not completed. No CI pass is claimed.
- **Remaining dependencies:** Await exact-head Android compile, emulator smoke, and instrumentation results; fix any reported failures. Keep Issue #62 open until the acceptance criteria pass.
- **Physical testing required:** No. Disposable local HTTPS MockWebServer only; no live Stripe, production service/database, real station token, UART, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** CustomerRentalUiTest.kt on branch test/android-customer-rental-ui; canonical status file on main.
- **Git commit / PR:** Follow-up commits 8b6b0cf560271be939c787a15809cc0b3fbb04a4 and b9e2034fc246d35ffe6c50214361b68497bdea9d; draft PR #119. Canonical status revision 025 committed separately.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; verification is pending.

## Session record — Issue #20 companion PR dependency verification (revision 026)

- **Task:** Verify the companion station-isolation test and migration/ORM parity changes that stack with PR #117 for Issue #20.
- **Responsible area:** Backend & API; database migration readiness; QA & security.
- **Status:** Read-only dependency review completed; both companion PRs have passing backend CI on their current fetched heads.
- **Completion evidence:** Fetched PR #25 and PR #27 current metadata and diffs. PR #25 head `5b13903f5f49db650f467f0581478c95d335375a` adds a regression test proving the same idempotency key can create distinct rentals for two independently authenticated stations. PR #27 head `432272dacf07b5f70129a89d454a29acd2828914` aligns migration 0007's primary-key type and named station/idempotency unique constraint with the SQLAlchemy ORM model; its station and rental lookup indexes remain present. Both PRs target `integration/pricing-webhook-safe`, the same base as PR #117.
- **Tests performed:** Read-only inspection of both PR diffs and exact-head GitHub Actions runs.
- **Test results:** PR #25 backend workflow `52197013973` completed successfully on exact head `5b13903f5f49db650f467f0581478c95d335375a`. PR #27 backend workflow `52197114163` completed successfully on exact head `432272dacf07b5f70129a89d454a29acd2828914`. PR #117 backend workflow `52218431119` remains queued on exact head `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`; no pass is claimed for PR #117.
- **Remaining dependencies:** Review merge order and combined-base compatibility for PRs #25, #27, and #117; await PR #117 exact-head CI; ensure all three are reviewed against the same current integration base and the complete Issue #20 criteria before closing the issue. Do not apply migration 0007 to any deployed database.
- **Physical testing required:** No. Test/migration source review only. No database migration execution, deployment, Stripe calls, UART access, serial writes, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update committed to `main`, revision 026.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; successful CI on open PRs is not merged or accepted completion. Physical acceptance remains 0%.

## Session record — PR #117 SQLite primary-key reflection correction (revision 026)

- **Task:** Diagnose and correct the two failing tests introduced by the schema-preflight nullability hardening.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Test fixture compatibility correction committed to the existing PR branch; exact-head CI queued.
- **Completion evidence:** Inspected failed exact-head backend run `52218431119` on commit `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`. The preflight treated SQLite's `INTEGER PRIMARY KEY` metadata as nullable even though it is the table's primary key; this caused the valid-schema test to fail and added `id` to the nullable-columns finding. Updated the script to validate `id` separately via `Inspector.get_pk_constraint()` and apply NOT NULL checks to the remaining required columns. Committed as `5082ff501a96a04a8634f624c450929af6ed41ef` on the existing PR #117 branch.
- **Tests performed:** Read the exact failing GitHub Actions job log `161478510543`; confirmed 91 tests passed and two preflight tests failed solely due to SQLite primary-key reflection semantics. Re-read the updated script and tests; fetched the new PR head and workflow run.
- **Test results:** Prior head `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`: 91 passed, 2 failed. Corrected exact head `5082ff501a96a04a8634f624c450929af6ed41ef`: backend workflow `52218561913` queued; no pass claimed.
- **Remaining dependencies:** Await workflow `52218561913` and inspect full job result. PR #116 run `52218021039` remains in emulator smoke test at latest check. Keep Issue #20 open until the preflight, migration PR #27, station-isolation PR #25, and complete acceptance checklist are integrated and reviewed.
- **Physical testing required:** No. No database was modified or migrated; no staging/production deployment, Stripe request/charge, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/scripts/check_customer_rental_idempotency_migration.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commit `5082ff501a96a04a8634f624c450929af6ed41ef`; existing draft PR #117.
- **Progress impact:** No weighted completion increase pending exact-head CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — concurrent status revision sequence reconciliation (revision 032)

- **Task:** Reconcile concurrent canonical status commits so the revision counter advances once for every committed status update and all work records remain preserved.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed.
- **Completion evidence:** Refreshed the canonical status and commit ancestry. The sequence begins at commit `689b45574ff0e4a1c74bc82503e92106f0be8dfe` with revision 022, followed by nine status commits: `8542c73dbacf0638f9bfb978b42a7fb9b350b312`, `2ec21f38d6694719dedba2e4d8e74c49026f9e20`, `0d06934ce9838b93ddf69181f4a2172c8063f40e`, `8cf9ab0b2fea85de65682c698ca28c47aeb0d721`, `a317633558bcf92cde4899524e38cfde01b975e6`, `5f9c1428cb2347dcea5454c982cefbd9dcb1474d`, `e76002ef2e9593d9579406ac8c3e5f272849d7ba`, `ec89b2b75477cfa05ec6d746d612c3ef427d3846`, and `2ac77e39e7c9312d7a7a5b19def42c81bd60e042`. Their file headers repeated or regressed revisions (022–025) despite each being a distinct committed update. All valid appended records are retained in the latest file. The next correct sequence number is 032: baseline 022 + nine status commits + this reconciliation commit.
- **Tests performed:** Inspected current canonical file, the commit list and parent chain, and each affected commit's status header. Updated only the revision header and appended this reconciliation record.
- **Test results:** Status-history consistency check only; no runtime tests applicable. No project completion credit changed.
- **Remaining dependencies:** Continue fetching latest blob SHA before every update and use compare-and-swap. Concurrent sessions must reconcile all intervening commits and preserve appended records before advancing the revision.
- **Physical testing required:** No. Coordination/documentation only. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status reconciliation commit on `main`, revision 032.
- **Progress impact:** Official weighted completion remains 60.1%. No engineering progress is inferred from status-file commits.

## Session record — PR #117 exact-head CI failure and SQLite primary-key fix (revision 027)

- **Task:** Diagnose the failed exact-head backend CI for the customer-rental migration preflight and verify the follow-up fix.
- **Responsible area:** Backend & API; QA & security; database migration readiness.
- **Status:** Failure diagnosed; PR owner pushed a focused fix; rerun is in progress.
- **Completion evidence:** Backend workflow `52218431119` failed on PR #117 head `9e80b49a19fc1adf22fb31b6c83c5117d6b93449`: 91 passed, 2 failed. Both failures arose because SQLAlchemy's SQLite inspector reports `id INTEGER PRIMARY KEY` as nullable; the preflight incorrectly included `id` in its explicit NOT NULL check. Review comment `8138161941` documented the failure and requested primary-key-aware handling. Refreshed PR #117 and confirmed owner commit `5082ff501a96a04a8634f624c450929af6ed41ef` now separates `REQUIRED_NOT_NULL_COLUMNS` from `REQUIRED_PRIMARY_KEY_COLUMNS`, validates the primary-key definition independently, and keeps explicit NOT NULL checks for the non-PK fields.
- **Tests performed:** Fetched exact-head workflow/job logs for failed run `52218431119`; reviewed current PR #117 patch and current exact-head workflow state.
- **Test results:** Failed run `52218431119`: 91 passed, 2 failed, both in preflight SQLite schema tests. Follow-up exact-head workflow `52218561913` on commit `5082ff501a96a04a8634f624c450929af6ed41ef` is in progress; no pass is claimed yet.
- **Remaining dependencies:** Await workflow `52218561913`; if green, re-check combined-base compatibility with PRs #25 and #27 and complete Issue #20 review before any issue closure or deployment. Do not apply migration 0007 to a deployed database.
- **Physical testing required:** No. CI diagnosis and source review only. No database migration execution, deployment, Stripe call, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session; PR owner changed `backend/scripts/check_customer_rental_idempotency_migration.py` on the existing PR #117 branch.
- **Git commit / PR:** Review comment `8138161941` on PR #117; owner fix commit `5082ff501a96a04a8634f624c450929af6ed41ef`; canonical status update committed to `main`, revision 027.
- **Progress impact:** No weighted completion increase while exact-head CI and combined integration review remain pending. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — PR #117 follow-up CI partial validation (revision 033)

- **Task:** Re-check the in-progress exact-head backend workflow after the SQLite primary-key nullability fix.
- **Responsible area:** Backend & API; QA & security; database migration readiness.
- **Status:** Core backend validation steps passed; workflow remains in progress on container/Compose checks.
- **Completion evidence:** Refreshed canonical status before recording this update. Confirmed PR #117 remains on follow-up head `5082ff501a96a04a8634f624c450929af6ed41ef`, workflow `52218561913`. Latest job state shows backend tests completed successfully and the real HTTP station API smoke test completed successfully. Backend container image build is still running; Docker Compose validation and Compose model checks are pending.
- **Tests performed:** Read-only fetch of latest GitHub Actions job and step summaries for exact PR head.
- **Test results:** Backend test suite: passed. Real HTTP station API smoke test: passed. Backend container image: in progress. Docker Compose validation/model: pending. Overall workflow conclusion is not yet available; do not record the PR as fully green.
- **Remaining dependencies:** Await container build and both Compose checks, then confirm final workflow conclusion on the same exact head. Continue combined PR #25/#27/#117 review before closing Issue #20 or enabling any deployed customer-rental endpoint.
- **Physical testing required:** No. Automated backend and HTTP smoke checks only. No deployed database migration, deployment, Stripe transaction, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update committed to `main`, revision 033.
- **Progress impact:** No weighted completion increase until the full workflow passes and integration review is complete. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — selected-plan assertion and current-head Android CI queue (revision 033)

- **Task:** Strengthen Issue #62 UI coverage by explicitly selecting a non-default rental plan and verifying the selected plan ID is the only pricing input sent to the backend.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Draft PR #119 updated; exact-current-head Android CI queued.
- **Completion evidence:** Added an explicit spinner selection of the second server-provided plan ($9 / 120 minutes) and changed the request assertion to require plan_id=2_hours. Confirmed the branch head is 0bd21321f0d5825c6b564727c7d81ba5efccdbb6 and PR #119 remains mergeable/draft. Exact-head Android workflow run 52218635852 was created and is queued. Previous run 52218485681 was cancelled after subsequent commits, so it is not counted as a result.
- **Tests performed:** Reviewed the final diff and checked PR metadata plus workflow runs associated with the exact head.
- **Test results:** Workflow 52218635852 is queued on exact head 0bd21321f0d5825c6b564727c7d81ba5efccdbb6. No compile, emulator, or instrumentation pass is claimed.
- **Remaining dependencies:** Await current-head CI, resolve any Kotlin/build/runtime failures, inspect instrumentation reports, and review PR #119 before considering Issue #62 complete.
- **Physical testing required:** No. Disposable local HTTPS MockWebServer and synthetic station credentials only; no live Stripe, production API/database, real station credential, UART, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** CustomerRentalUiTest.kt on branch test/android-customer-rental-ui; canonical status file on main.
- **Git commit / PR:** Latest implementation commit 0bd21321f0d5825c6b564727c7d81ba5efccdbb6; draft PR #119. Canonical status revision 033 committed separately.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; implementation awaits exact-head verification.


## Session record — customer kiosk shell access-control test coverage review (revision 034)

- **Task:** Review the customer kiosk shell's operator-gate and customer/operator separation against Issue #15 acceptance.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Review completed; missing screen-specific access-control regression coverage reported on the existing PR #85.
- **Completion evidence:** Re-fetched canonical status revision 033 and reviewed PR #85 exact head `d1aeb16c2bfa2baf2d6068535472df3c91d1746d`, its three-file diff, and Android manifest/activity code. The customer launcher is separate from MainActivity, MainActivity is non-exported, and operator entry requires a server-verified admin token. The exact-head workflow is a build/emulator smoke workflow, but PR #85 adds no dedicated CustomerKioskActivity instrumentation test. Therefore it does not yet verify that customer UI never exposes API/device credentials, Stripe configuration, or diagnostic controls, nor that invalid admin credentials cannot launch diagnostics.
- **Tests performed:** Read-only review of PR metadata/diff, current integration-branch `/api/v1/admin/summary` route, and exact-head workflow `52199538261` job steps.
- **Test results:** Android workflow `52199538261` completed successfully on exact head `d1aeb16c2bfa2baf2d6068535472df3c91d1746d`; steps included debug APK build, TS58 protocol unit tests, emulator smoke test, and instrumentation report upload. No new CustomerKioskActivity-specific test was added or executed by this review. The generic smoke pass does not prove the access-control acceptance criteria.
- **Review finding:** Submitted COMMENT review `6525684842` on PR #85 requesting disposable-HTTPS instrumentation tests for credential/configuration/diagnostic isolation and invalid-versus-valid admin-token operator launch behavior.
- **Remaining dependencies:** PR #85 owner should add the screen-specific instrumentation tests and verify the actual customer shell on the target TS58 resolution/orientation. Checkout remains intentionally disabled in this slice; payment/recovery and physical acceptance remain separate gates.
- **Physical testing required:** No for this source review; final kiosk usability/launch acceptance requires physical TS58 screen validation. No battery release or hardware operation was performed. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only; reviewed `AndroidManifest.xml`, `CustomerKioskActivity.kt`, and `JuicedApi.kt`.
- **Git commit / PR:** PR #85 exact head `d1aeb16c2bfa2baf2d6068535472df3c91d1746d`; workflow `52199538261`; review `6525684842`. Canonical status update committed to `main`.
- **Progress impact:** No weighted completion increase. Exact-head build/emulator CI passed, but screen-specific security tests and physical kiosk acceptance remain open. Official overall remains 60.1%; physical battery acceptance remains 0%.


## Session record — PR #119 customer checkout UI test fixture review (revision 035)

- **Task:** Independently review the customer rental catalog and checkout instrumentation tests for fixture correctness and acceptance coverage.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Review completed; one fixture inconsistency reported on the existing PR. No duplicate branch or runtime change created.
- **Completion evidence:** Confirmed PR #119 is the active implementation for Issue #62 and reviewed its exact current diff and the tested `MainActivity` success callback. The test loads a two-plan catalog, selects `2_hours` at 900 minor units, and verifies the client submits only the selected plan ID without a price. However, its mocked rental-creation response returns 600 minor units; the activity displays the server-returned amount in the confirmation. The fixture therefore models a $6.00 rental after selecting the $9.00 plan and does not validate the selected plan's server price through confirmation.
- **Tests performed:** Read Issue #62 acceptance criteria, PR #119 exact diff, the relevant `MainActivity` plan-selection and confirmation logic, and exact-head workflow run `52218635852`.
- **Test results:** No tests executed by this review. Android workflow `52218635852` remains in progress on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`; no pass is claimed. Review note posted as PR conversation comment ID `8138175780`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/119.
- **Remaining dependencies:** PR #119 owner should change the mock response to `amount_minor: 900` and assert the confirmation displays `9.00`; then await exact-head Android CI and instrumentation report review. Keep Issue #62 open until CI and review pass.
- **Physical testing required:** No. Disposable local HTTPS instrumentation review only; no live Stripe, production endpoint, hardware, serial, or battery action. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138175780` on PR #119; canonical status update on `main`, revision 035.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; review feedback is not implementation or test completion.


## Session record — exact-head CI completion for PRs #116, #117 and #64 (revision 034)

- **Task:** Reconcile the latest completed Android/backend/backup CI gates and verify that the previously identified source/test findings are covered by the corrected heads.
- **Responsible area:** Android & kiosk; Backend & API; QA & security; deployment reliability.
- **Status:** Three exact-head workflows completed successfully. PRs remain open; no merge or deployment performed.
- **Completion evidence:** Re-fetched canonical status from `main` at blob `e746d121a76dfeb8067269782fe46157c239348c`, revision 033. Confirmed PR #116 exact head `5760c8175444507976139f2009b4c79506f13b36`, PR #117 exact head `5082ff501a96a04a8634f624c450929af6ed41ef`, and PR #64 exact head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c`. PR #117's latest code now validates lookup-index name-to-column mappings, rejects nullable non-PK required fields, and validates the primary key separately, addressing the semantic index and SQLite primary-key reflection findings raised during this session. PR #64's corrected failure-injection test uses a real SQLite destination connection and the exact-name/valid-manifest retention rule remains in place.
- **Tests performed:** Fetched exact-head workflow summaries and inspected every job step for runs `52218021039`, `52218561913`, and `52218480408`.
- **Test results:** PR #116 Android run `52218021039` passed all steps on exact head `5760c8175444507976139f2009b4c79506f13b36`, including TS58 ABI/APK build, protocol unit tests, emulator smoke test, and instrumentation report upload. PR #117 backend run `52218561913` passed all steps on exact head `5082ff501a96a04a8634f624c450929af6ed41ef`, including backend tests, real HTTP station API smoke test, container build, and Docker Compose validation/model check. PR #64 backup/restore run `52218480408` passed all 11 backup tests on exact head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c`. PR #119's latest exact-head Android run `52218635852` remains in progress on `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`; no pass is claimed for it.
- **Remaining dependencies:** PR #116 still needs broader backend station isolation/revocation, migration rollout, and physical TS58 Android 10 validation; CI does not replace physical acceptance. PR #117 remains draft/open and must be reconciled with PR #25 station isolation and PR #27 migration parity on the same integration base before Issue #20 closure; no migration was applied to a deployed database. PR #64 remains open and not mergeable against its current main base; reconcile the base and review stack before merge. Await PR #119 exact-head Android CI.
- **Physical testing required:** No for these CI checks. No real credential provisioning, Bluetooth pairing, live Stripe call/charge, UART access, serial write, battery release, staging/production deployment, or database migration occurred. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this synchronization/review session; source fixes were authored on existing PR branches.
- **Git commit / PR:** Existing PRs #116, #117, and #64; PR #117 review finding ID `6525682763` is addressed in the corrected source/test commit. Canonical status update committed to `main`.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; successful CI on open PRs is not merged integration or physical acceptance. Physical acceptance remains 0%.


## Session record — PR #117 exact-head backend CI confirmation (revision 035)

- **Task:** Verify the latest customer-rental idempotency and migration-preflight PR on its current exact head.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Exact-head CI verification completed successfully; PR remains open/draft and integration review remains pending.
- **Completion evidence:** Refreshed PR #117 metadata and confirmed its current head is `5082ff501a96a04a8634f624c450929af6ed41ef`. Workflow run `52218561913` is tied to that exact head and completed successfully. Inspected the job steps; backend tests, real HTTP station API smoke test, backend container build, Docker Compose validation, and Compose model check all passed.
- **Tests performed:** Fetched exact PR head, workflow run metadata, and all job-step results.
- **Test results:** PR #117 backend workflow `52218561913`: SUCCESS on exact head `5082ff501a96a04a8634f624c450929af6ed41ef`. Earlier failures/cancellations on older SHAs are historical and are superseded only for this exact head by the successful run. This does not establish migration execution against a deployed database or full Issue #20 completion.
- **Remaining dependencies:** Review PR #117's migration preflight semantics and combine/review its dependency chain with PR #25 station isolation and PR #27 migration parity on a compatible integration base. Do not apply migration 0007 to a deployed database until approved and preflighted. Keep Issue #20 open until all acceptance criteria are satisfied.
- **Physical testing required:** No for automated backend CI. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Existing PR #117; exact-head CI run `52218561913`; canonical status update on `main`, revision 035.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; successful CI on an open branch is not merged release verification.

## Session record — Android Keystore instrumentation CI verification (revision 036)

- **Task:** Verify Android Keystore credential-storage instrumentation tests on their exact PR head and reconcile the successful result.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** PR #116 exact-head automated verification completed successfully; PR remains open/draft pending integration review.
- **Completion evidence:** Confirmed PR #116 head `5760c8175444507976139f2009b4c79506f13b36` and workflow run `52218021039` completed successfully. Downloaded and inspected artifact `juiced-android-instrumentation-reports` (artifact ID `18019356436`). Its JUnit XML reports 32 tests, 0 failures, 0 errors, 0 skipped. `DeviceCredentialStoreTest` specifically passed all six tests: blank credential rejection, corrupted ciphertext cleanup, save/load without plaintext persistence, missing ciphertext cleanup, missing IV cleanup, and clearing encrypted data plus Keystore key.
- **Tests performed:** Inspected exact-head workflow job steps and downloaded/parsed the instrumentation JUnit XML report.
- **Test results:** PR #116 Android workflow `52218021039`: SUCCESS on exact head `5760c8175444507976139f2009b4c79506f13b36`; 32 instrumentation tests passed, including all six DeviceCredentialStore tests. This is emulator CI evidence, not physical TS58 Android 10 acceptance.
- **Remaining dependencies:** PR #116 still needs normal review/integration with the backend station-credential flow and physical TS58 validation at the appropriate later gate. PR #119 current exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` remains in Android CI run `52218635852`; at last check the ABI/APK build step was in progress.
- **Physical testing required:** No for CI verification. No real station credential provisioned, no live Stripe, production deployment, UART access, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** No runtime files changed in this verification; canonical status file only.
- **Git commit / PR:** PR #116 exact-head workflow `52218021039`; artifact `18019356436`; canonical status revision 036 on main.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; successful open-PR CI is not merged integration or physical acceptance.

## Session record — PR #84 dynamic location-path encoding repair (revision 036)

- **Task:** Fix the remaining unencoded API-derived location identifier in the owner dashboard hardening PR.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Source fix and regression test committed to the existing draft PR #84; automated CI not yet available on the current head.
- **Completion evidence:** Re-fetched PR #84 current head and review comments. Confirmed `toggleLocation(id)` concatenated the API-derived identifier directly into `/api/v1/admin/locations/{id}/update`, unlike adjacent `editLocation(id)` which already used `encodeURIComponent`. Updated `toggleLocation` to encode the identifier and added a focused static regression test asserting the encoded route and rejecting the prior unencoded form.
- **Tests performed:** Inspected the exact current dashboard and static test files after sequential branch commits; queried exact-head GitHub Actions for both pull_request and push events.
- **Test results:** Source verification confirms the updated function contains `encodeURIComponent(id)` and the new focused regression test is present. No GitHub Actions run was returned for exact head `37f8c81634227de7e79ea285dbe7135639485c3e`; no automated test pass is claimed. PR #6 adds a general backend test workflow but remains open/unmerged, so its workflow is not available from the current main base.
- **Remaining dependencies:** Run the backend static test suite on this exact PR head once an available workflow includes it; review and integrate PR #84 only after its base PR #42 is reconciled and the dashboard security review is complete. Browser-level hostile-payload tests remain a separate acceptance gap.
- **Physical testing required:** No. Dashboard-only path-hardening change. Physical battery testing remains NO-GO.
- **Files changed:** `backend/dashboard.html`; `backend/tests/test_dashboard_safe_rendering.py`; `JUICED_PROJECT_STATUS.md`.
- **Git commit / PR:** Commits `f792eb3060a0116a930ef606bedbe8c0a00fdcf0` and `37f8c81634227de7e79ea285dbe7135639485c3e` on existing PR #84: https://github.com/jxyspersonal-ux/Juiced-platform/pull/84.
- **Progress impact:** No weighted area or overall completion increase until automated tests and integration review pass. Official overall remains 60.1%; no physical acceptance credit.


## Session record — concurrent status revision sequence reconciliation (revision 040)

- **Task:** Reconcile concurrent status-file commits following revision 032 and restore a monotonic revision counter.
- **Responsible area:** Project coordination / cross-workstream verification.
- **Status:** Completed.
- **Completion evidence:** Inspected the linear status-file commit chain after revision 032. Seven committed status updates followed it: `0f2aaac825ec0227b1aa1d19eadebea2e2be4802`, `059cfa79dbe6c8786c6e7c5ed3f377fe7d09e400`, `502d80d3da7746402b9722d94f0cb75e5c7abfb9`, `721fd8dd4aa5a05728270a34ac9b2e58cd9fa6d0`, `2eedf6629c5479cbdec5e8ece1ba599df1bed3e0`, `cfb85c46786b55a87e5a386b2d51fd7357074c56`, and `beb71eece5c91a4fb98ee8a2eb788a055bd28674`. Their headers repeated revisions 032, 033, 034, and 035 instead of incrementing once per commit. All appended work records are preserved. Starting from revision 032, those seven updates should occupy 033–039; this reconciliation commit advances the canonical header to 040.
- **Tests performed:** Re-fetched the current canonical file and inspected commit history plus the status header at each intervening commit.
- **Test results:** Revision/history consistency check only; no runtime tests applicable. No project completion credit changed.
- **Remaining dependencies:** Every concurrent updater must fetch the newest blob and increment from the latest header; when parallel commits share a stale parent, reconcile the full linear history before further updates.
- **Physical testing required:** No. Documentation/coordination only. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status reconciliation commit on `main`, revision 040.
- **Progress impact:** Official weighted completion remains 60.1%; no implementation or verification credit is inferred from documentation commits.



## Session record — inventory reconciliation audit-attribution review (revision 041)

- **Task:** Review the inventory reconciliation workflow for audit integrity and verify its observational-only behavior.
- **Responsible area:** Backend & API; dashboard/business features; QA & security.
- **Status:** Review completed; audit-attribution limitation reported on the existing PR #82. No duplicate implementation branch or runtime code change created.
- **Completion evidence:** Re-fetched canonical status revision 040 and reviewed PR #82 exact head `00b0bbe1f46ccc60a79580ce05d562671e689a75`, including reconciliation endpoints, OpenAPI contract, and tests. Confirmed GET/POST routes are admin-authenticated by the existing handler gate; POST snapshots assigned serials, preserves duplicate observations, calculates missing/unexpected/duplicate discrepancies, and writes the reconciliation and audit row in one transaction without mutating bank status or telemetry. Identified that `actor_ref` is caller-supplied and not bound to an authenticated individual; the shared admin bearer proves authorization, not the named person's identity.
- **Tests performed:** Read-only review of PR diff and exact-head workflow `52199110000` job steps.
- **Test results:** Dedicated inventory reconciliation workflow `52199110000` completed successfully. Regression coverage exercises missing/unexpected/duplicate observations, bounded input validation, history retrieval, audit event creation, and confirms inventory status remains unchanged. This does not verify physical stock or an individual operator's identity.
- **Review finding:** Submitted COMMENT review `6525691281` on PR #82, requesting that `actor_ref` be documented as a self-reported operator reference (or bound to an authenticated principal) and that test/documentation wording not imply verified identity.
- **Remaining dependencies:** PR #82 owner should clarify audit-attribution semantics. Physical reconciliation still requires an operator to count actual stock; this API records the observation but does not verify physical truth. Review and merge remain separate from deployment acceptance.
- **Physical testing required:** Yes for real inventory reconciliation; no hardware command or battery release is required. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only; reviewed `backend/app.py`, `backend/openapi.yaml`, `backend/tests/test_flow.py`, and the workflow file.
- **Git commit / PR:** PR #82 exact head `00b0bbe1f46ccc60a79580ce05d562671e689a75`; workflow `52199110000`; review `6525691281`. Canonical status update committed to `main`.
- **Progress impact:** No weighted completion increase. CI verifies the code path, but physical inventory reconciliation and trustworthy operator attribution remain separate acceptance requirements. Official overall remains 60.1%; physical battery acceptance remains 0%.


## Session record — PR #116 exact-head Android instrumentation CI confirmation (revision 042)

- **Task:** Verify the Android Keystore credential-store instrumentation tests on the latest PR #116 head.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Exact-head Android CI verification completed successfully; PR remains open/draft and broader station credential acceptance remains incomplete.
- **Completion evidence:** Confirmed PR #116 current head `5760c8175444507976139f2009b4c79506f13b36`. Workflow run `52218021039` completed successfully on that exact SHA. Inspected the complete job: debug APK build, TS58 native ABI check, TS58 protocol unit tests, emulator smoke test, and instrumentation report upload all passed. The PR's instrumentation suite now includes round-trip encryption/no plaintext, clear/key deletion, corrupt ciphertext cleanup, missing-ciphertext cleanup, missing-IV cleanup, and blank-token rejection.
- **Tests performed:** Fetched exact PR head, exact-head workflow metadata, and all job/step conclusions.
- **Test results:** PR #116 Android run `52218021039`: SUCCESS on exact head `5760c8175444507976139f2009b4c79506f13b36`; every listed job step passed. This verifies the instrumentation test slice in CI, not physical TS58 Android 10 acceptance or complete backend station credential isolation/revocation.
- **Remaining dependencies:** Review/merge PR #116 with its correct base; complete backend station identity isolation/revocation and migration rollout; verify actual station provisioning and Android 10 compatibility on TS58 under a supervised plan. No real station credential was provisioned in this run.
- **Physical testing required:** No for CI. Physical TS58 Android 10 validation remains a separate required gate; physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Existing PR #116; exact-head run `52218021039`; canonical status update on `main`, revision 042.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; CI success on an open PR is not physical acceptance or merged release verification.

## Session record — port station-isolation acceptance into current idempotency PR (revision 043)

- **Task:** Reconcile Issue #20's station-isolation test with the current integration base and avoid relying on a stale, non-mergeable companion branch.
- **Responsible area:** Backend & API; QA & security; project coordination.
- **Status:** Ported the station-scoped same-key/different-station test into PR #117; exact-head backend CI is running. Supersession notes posted to stale companion PRs.
- **Completion evidence:** Compared PR #25 base/head and PR #27 base/head against the current integration base used by PR #117. The current integration branch contains migration 0007 with the ORM-aligned `SERIAL PRIMARY KEY`, required NOT NULL fields, named station/idempotency unique constraint, and both lookup indexes. PR #27's one-commit diff is a comment/formatting re-expression of that schema, so no functional migration delta remains on the current integration base. PR #25's station-isolation test is not present in the current integration branch. Ported its acceptance case into `backend/tests/test_customer_rental_idempotency_concurrency.py` on PR #117, using the existing `provision_station` helper and asserting the same idempotency key yields independent rentals and request rows for two authenticated station identities. Added coordination comments to PR #25 (comment `8138204074`) and PR #27 (comment `8138204528`) explaining the ported test and the already-present migration schema; no PR was closed or merged.
- **Tests performed:** Compared commit ancestry and changed-file summaries for PRs #25, #27, #117; fetched current integration-base migration and station test; reviewed the ported test source. Queried exact-head backend workflow `52218855435` for new PR #117 head `9c650e5670d274f1e734307fe932aa31aa837a13`.
- **Test results:** On exact head `9c650e5670d274f1e734307fe932aa31aa837a13`, backend tests and real HTTP station API smoke test passed; container image build is still running and Compose checks are pending. Do not call the full workflow green yet. Prior PR #117 head `5082ff501a96a04a8634f624c450929af6ed41ef` passed all workflow steps before this additional station-isolation test was added.
- **Remaining dependencies:** Await workflow `52218855435` and inspect all remaining steps. PR #25/#27 owners should confirm whether the stale companion PRs can be closed as superseded; do not merge their diverged branches without rebasing/review. Issue #20 remains open until exact-head CI and the integrated acceptance matrix are reviewed.
- **Physical testing required:** No. No database migration, staging/production deployment, Stripe request/charge, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_customer_rental_idempotency_concurrency.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commit `9c650e5670d274f1e734307fe932aa31aa837a13`; existing draft PR #117. PR #25/#27 coordination comments `8138204074` and `8138204528`.
- **Progress impact:** No weighted completion increase until full exact-head CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — PR #117 full idempotency acceptance CI pass (revision 044)

- **Task:** Verify the added station-isolation acceptance case together with concurrent/restart idempotency and migration-preflight coverage on the current integration base.
- **Responsible area:** Backend & API; QA & security; database rollout readiness.
- **Status:** All backend CI steps passed on the latest PR #117 head; Issue #20 remains open pending final dependency/merge review.
- **Completion evidence:** Confirmed PR #117 current head `9c650e5670d274f1e734307fe932aa31aa837a13`. The branch now contains tests for concurrent same-station/same-key submissions, persistence across engine restart, same-key isolation across two authenticated station identities, plus the read-only schema preflight and its nullability/index/primary-key regression cases. Compared the companion PR bases: current integration base `50af3b84bda224a9f2a83f879bf35660206f8e05` already contains migration 0007 with the intended ORM-aligned DDL; PR #25's station-isolation test was absent from that base and was ported into PR #117. Comments were posted on PR #25 and #27 to identify the duplicate/stale work; neither was closed or merged.
- **Tests performed:** Queried exact-head GitHub Actions run `52218855435` and inspected every job step.
- **Test results:** Run `52218855435` passed backend tests, real HTTP station API smoke test, backend container image build, Docker Compose validation, Compose model check, and job cleanup. This validates the combined PR #117 test/preflight slice on its current head; it does not run a migration against a deployed database or establish production readiness.
- **Remaining dependencies:** Review the full Issue #20 acceptance matrix against existing exact-retry/changed-payload coverage, the current migration DDL, station-scoped isolation, concurrent requests, restart persistence, and preflight. Confirm PR #25/#27 owners' disposition of the now-stale/duplicate branches. Keep the endpoint blocked on deployed databases until migration 0007 is applied under an approved change and the read-only preflight passes. No production migration or deployment.
- **Physical testing required:** No. No database migration was applied, no Stripe request/charge, UART access, serial write, hardware dispatch, physical battery release, or deployment occurred. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_customer_rental_idempotency_concurrency.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commit `9c650e5670d274f1e734307fe932aa31aa837a13`; draft PR #117; PR #25/#27 coordination comments `8138204074` and `8138204528`.
- **Progress impact:** No weighted completion increase until code is integrated in the correct base and rollout preflight is operationally exercised. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — adjustment-ledger migration runbook gap (revision 045)

- **Task:** Audit the active Stripe adjustment-ledger foundation for safe existing-database rollout documentation and close the missing migration-sequence instruction.
- **Responsible area:** Backend & API; Payments & Stripe; QA & security (database rollout safety).
- **Status:** Documentation-only follow-up completed; draft PR opened and stacked on PR #97, itself stacked on PR #76.
- **Completion evidence:** Reviewed PR #97 exact head `819c93f1ff869e584c4ef037b277fd52a75ab158`, its model, migration `0009_stripe_adjustment_ledger.sql`, tests, and PR #76's README baseline. The existing-database migration instructions ended at migration 0007 and the fee-reconciliation section separately mentioned 0008; migration 0009 was omitted. The 0009 patch creates only adjustment and event-receipt tables; it does not implement webhook processing, BalanceTransaction reconciliation, allocation deltas, or adjustment-aware settlement reporting. Updated the README sequence to 0002–0009 and documented the dependency/functional limits.
- **Tests performed:** Read-only review of exact PR #97 source/migration and existing README; verified new branch commit and PR metadata.
- **Test results:** Documentation-only change; no runtime tests applicable. PR #97 backend workflow run `52210134435` passed on its recorded exact head, covering backend tests, HTTP station API smoke test, container build, and Compose validation. This does not verify the migration was applied to a deployed database or that adjustment processing exists.
- **Remaining dependencies:** PR #76 then #97 must be reviewed/merged in stack order before this PR. Future adjustment processing and reconciliation remain incomplete. Existing databases must be backed up and migrations applied only through an approved, verified rollout; no migration was run here.
- **Physical testing required:** No. No database migration, Stripe request/charge/refund, production deployment, UART access, serial write, hardware dispatch, or battery release occurred. Physical battery testing remains NO-GO.
- **Files changed:** `backend/README.md`.
- **Git commit / PR:** Commit `894d6017e41ce8bcf552a8d4da459947a1dcf284`; draft PR #120: https://github.com/jxyspersonal-ux/Juiced-platform/pull/120 (base `feature/refund-adjustment-ledger`, head `docs/adjustment-ledger-migration-runbook`).
- **Progress impact:** No weighted completion increase. Official overall remains 60.1%; migration documentation is not migration execution or completed adjustment processing.


## Session record — PR #64 restore publication no-clobber race review (revision 046)

- **Task:** Independently review the SQLite backup/restore implementation for residual data-loss and recovery-integrity risks.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Review completed; one additional restore-safety race reported on the existing PR. No duplicate implementation branch or runtime code change created.
- **Completion evidence:** Refreshed PR #64 exact head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c` and reviewed the full backup/restore diff. Previously reported gaps for manifest verification, Render production detection, retention filename scoping, and temporary-file cleanup are addressed in this head. The exact-head workflow `52218480408` passed. New finding: `restore_to_new_target()` checks `target.exists()` and later publishes with `os.replace(temp, target)`. A concurrent process can create the target between those operations, and `os.replace` will overwrite it. This breaks the explicit refusal-to-overwrite guarantee under a race.
- **Tests performed:** Inspected current PR patch, review thread history, and exact-head workflow run. Posted focused review note ID `8138223556`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/64.
- **Test results:** Existing exact-head workflow `52218480408` succeeded on the current PR head. No new tests were executed by this review. The no-clobber race is not covered by the current suite.
- **Remaining dependencies:** Publish the verified temporary restore file with an atomic create-if-absent primitive (e.g. same-filesystem hard link with `FileExistsError` handling and temp unlink), or an equivalent portable no-clobber operation. Add a deterministic test creating the target between initial validation and publication and verify existing bytes are preserved. Re-run backup/restore CI on the exact updated head.
- **Physical testing required:** No. Disposable SQLite recovery tests only; no production database replacement, payments, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138223556` on PR #64; canonical status update on `main`, revision 046.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; an open PR and CI pass do not establish production recovery acceptance.

## Session record — verify customer rental creation has no payment or dispatch side effects (revision 047)

- **Task:** Complete Issue #20's safety acceptance by asserting idempotent customer rental creation does not initiate payment or create a hardware command.
- **Responsible area:** Backend & API; Payments & Stripe; hardware release safety; QA & security.
- **Status:** Added explicit negative assertions to the existing PR #117 station-isolation test; exact-head backend CI queued.
- **Completion evidence:** Re-read the current integration-base `create_customer_rental` endpoint and confirmed its path creates only the `Rental` and `CustomerRentalRequest` rows; it does not call Stripe or enqueue a `DeviceCommand`. Strengthened the two-station same-key test in `backend/tests/test_customer_rental_idempotency_concurrency.py` to assert each resulting rental remains `payment_status == "unpaid"`, has no `payment_intent_id`, and has zero associated `DeviceCommand` rows. Commit: `2f1f001bef5729dad4d9b6926f87d0e089912a13`.
- **Tests performed:** Reviewed updated test source and queried exact-head Actions run `52219036347`.
- **Test results:** PR #117 exact head `2f1f001bef5729dad4d9b6926f87d0e089912a13` workflow `52219036347` is queued; no CI pass claimed for these new assertions. The immediately preceding head `9c650e5670d274f1e734307fe932aa31aa837a13` passed all backend tests, real HTTP smoke, container build, and Compose checks.
- **Remaining dependencies:** Await run `52219036347` and inspect the full job result. Keep Issue #20 open until the final exact-head checks and dependency review are complete. No live payment or hardware behavior is enabled by these tests.
- **Physical testing required:** No. No Stripe request/charge, production/staging database migration, deployment, UART access, serial write, hardware dispatch, or physical battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_customer_rental_idempotency_concurrency.py` on branch `test/customer-rental-idempotency-concurrency`; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Commit `2f1f001bef5729dad4d9b6926f87d0e089912a13`; existing draft PR #117.
- **Progress impact:** No weighted completion increase pending exact-head CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #64 backup operations acceptance and restore race review (revision 048)

- **Task:** Continue independent acceptance review of the SQLite backup/restore work against Issue #51.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Review completed; two further acceptance gaps reported on the existing PR. No duplicate implementation branch or runtime code change created.
- **Completion evidence:** Re-fetched PR #64 exact head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c` and reviewed its current patch, issue scope, prior comments, and successful exact-head workflows `52218480408` and `52218474991`. The implementation now includes SQLite online backup, sidecar checksum/schema validation, exact generated-name retention, Render production detection, and cleanup on backup-copy failure. Two gaps remain: (1) restore target publication uses an existence precheck followed by `os.replace`, which can overwrite a target created in the race window; (2) Issue #51 requires configurable backup frequency and failure reporting, while the current README leaves scheduling to operator choice and only provides stderr/non-zero CLI failure, without a concrete scheduler/alert contract.
- **Tests performed:** Inspected the current PR diff, test suite, README, exact-head workflow results, and Issue #51 acceptance criteria. Posted review comments `8138223556` (atomic no-clobber restore publication) and `8138238459` (scheduler and operational failure-notification prerequisite).
- **Test results:** Exact-head CI `52218480408` and `52218474991` succeeded on `53b2ead31543a69bb07b2c3cb6ddc3c51378758c`. No new tests executed by this review; no-clobber race and scheduler/alert path are not covered by those runs.
- **Remaining dependencies:** Use an atomic create-if-absent publication primitive and a deterministic race test; document and configure a supported scheduler for the selected host plus a failure-notification/monitoring path, or explicitly record those as deployment prerequisites and keep Issue #51 open until verified.
- **Physical testing required:** No. Disposable SQLite backup/restore only; no production restore, payment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment IDs `8138223556` and `8138238459` on PR #64; canonical status update on `main`, revision 048.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; an open PR and CI success do not establish production recovery acceptance.


## Session record — PR #117 latest exact-head backend CI confirmation (revision 049)

- **Task:** Verify the follow-up customer-rental idempotency and migration-preflight commit after the no-payment/no-dispatch assertions were added.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Exact-head backend CI passed; PR remains open/draft and merge/migration acceptance remains pending.
- **Completion evidence:** Refreshed PR #117 and confirmed its new current head is `2f1f001bef5729dad4d9b6926f87d0e089912a13`, one commit ahead of the previously passing head. Workflow run `52219036347` is tied to this exact new SHA and completed successfully. Inspected all job steps: backend tests, real HTTP station API smoke test, backend container image build, Docker Compose validation, and Compose model check passed. The new commit added assertions that station-scoped customer rental creation leaves both rentals unpaid, without a payment-intent ID or DeviceCommand rows.
- **Tests performed:** Compared previous and current PR heads; fetched exact-head Actions run and every job step; reviewed the new test diff and latest review discussion.
- **Test results:** PR #117 backend CI `52219036347`: SUCCESS on exact head `2f1f001bef5729dad4d9b6926f87d0e089912a13`. This verifies automated backend tests and smoke/build checks, not deployed migration application or production hardware/payment behavior.
- **Remaining dependencies:** Review migration-preflight compatibility with actual target database dialect/schema; coordinate the station-idempotency test's single ownership with PR #25 (the test is intentionally ported into #117 because #25 is stale/diverged); review and merge in dependency order. Do not apply migration 0007 to a deployed database until approved and preflighted.
- **Physical testing required:** No for backend CI. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Existing PR #117; exact-head workflow `52219036347`; canonical status update on `main`, revision 049.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; CI success on an open PR is not merged release verification.


## Session record — PR #119 exact-head Android UI CI failure diagnosis (revision 050)

- **Task:** Diagnose the customer rental catalog/checkout instrumentation workflow failure on the exact PR head.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** CI failure root cause identified and reported to the existing PR owner; no duplicate implementation created.
- **Completion evidence:** PR #119 remains at head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`. Workflow `52218635852` completed with failure in `Run Android emulator smoke test`; APK build, TS58 native ABI check, TS58 protocol unit tests, and artifact upload succeeded. Downloaded job logs and traced all six `CustomerRentalUiTest` setup failures to `CustomerRentalUiTest.kt:215`: `server.url("/")` is invoked inside `scenario.onActivity`, and MockWebServer's `url()` calls `getHostName()`/reverse DNS, triggering `NetworkOnMainThreadException` on the Android main thread. This occurs before the customer API requests, so it is a test harness/thread-affinity defect, not evidence of a JUICED API request failure. Also re-confirmed the success fixture selects the 2-hour/$9 plan but returns a mocked 600-minor-unit ($6) rental response.
- **Tests performed:** Inspected exact-head Actions job and decoded logs, isolated stack trace to `MockWebServer.getHostName`, and re-read the instrumentation test and current activity flow. Posted review comment `8138260639`: https://github.com/jxyspersonal-ux/Juiced-platform/pull/119.
- **Test results:** PR #119 run `52218635852`: FAILED on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`; all six customer UI tests fail during setup due to main-thread hostname resolution. APK build and TS58 protocol unit tests passed, but customer UI coverage is NOT verified. No CI pass claimed.
- **Remaining dependencies:** Compute the MockWebServer HTTPS base URL outside `scenario.onActivity` on the instrumentation thread, then set the field inside the UI callback; fix the selected-plan mock response to 900 and assert `9.00` confirmation; rerun full instrumentation tests and inspect report.
- **Physical testing required:** No. Disposable local HTTPS test only; no live Stripe, production API, physical TS58, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment ID `8138260639` on PR #119; canonical status update on `main`, revision 050.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; a failed instrumentation run does not satisfy Issue #62.


## Session record — PR #119 Android customer checkout instrumentation failure diagnosis (revision 051)

- **Task:** Diagnose the exact-head Android CI failure for the customer rental catalog/checkout instrumentation tests without duplicating the active implementation.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Failure isolated to test setup and reported on the existing PR #119; no source branch changes made in this review.
- **Completion evidence:** Confirmed PR #119 exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` and workflow `52218635852` completed with failure. The APK build, TS58 ABI check, protocol unit tests, and artifact upload succeeded. The instrumentation report recorded 32 tests: 26 passed and 6 failed. All six failures share `android.os.NetworkOnMainThreadException` at `CustomerRentalUiTest.kt:215`: `launchAndVerifyStation()` calls `MockWebServer.url("/")` from inside `ActivityScenario.onActivity`; MockWebServer performs hostname resolution on the Android UI thread. Posted review comment `8138259578` requesting URL construction off the UI thread / a literal localhost URL. The earlier $9.00 selected-plan fixture mismatch was also preserved in that review.
- **Tests performed:** Inspected exact-head workflow summary, every job step, decoded job logs, and failure stack traces; verified the shared failure origin and exact affected tests.
- **Test results:** PR #119 run `52218635852`: FAILED on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`; 26/32 instrumentation tests passed, 6 failed due to the shared UI-thread hostname lookup. This is a test fixture defect, not evidence of a production API failure. PR #117 run `52219036347` passed all backend tests, real HTTP station API smoke, container build, and Compose checks on exact head `2f1f001bef5729dad4d9b6926f87d0e089912a13`.
- **Remaining dependencies:** PR #119 owner must move MockWebServer URL/hostname resolution off the main thread, correct the selected-plan confirmation fixture to `amount_minor: 900`, assert the $9.00 confirmation, and rerun Android CI on the new exact head. Do not count PR #119 complete until the full instrumentation workflow passes.
- **Physical testing required:** No for this test-fixture diagnosis. No live Stripe request/charge, production deployment, credential provisioning, Bluetooth scan, UART access, serial write, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment `8138259578` on existing PR #119; canonical status update on `main`, revision 051.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; an open PR with failed exact-head CI is not verified completion. Physical acceptance remains 0%.


## Session record — PR #64 restore failure-path and no-clobber review (revision 52)

- **Task:** Continue independent acceptance review of the SQLite backup/restore implementation against Issue #51.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Review completed; two additional restore-safety gaps reported on the existing PR. No duplicate implementation branch or runtime code change created.
- **Completion evidence:** Refreshed PR #64 current head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c` and inspected `backend/backup.py`, `backend/tests/test_backup.py`, the runbook, and the exact-head workflow. Existing CI run `52218480408` passed, and earlier review fixes now validate backup manifests, constrain retention to tool-owned names, and clean up failed backup-copy temporary files. Two restore-path gaps remain: target publication uses an existence precheck followed by `os.replace`, which can overwrite a target created in the race window; and a failure during the restore-side `src.backup(out)` phase closes connections but can leave the temporary restore database behind.
- **Tests performed:** Read-only review of current PR source/tests/docs and exact-head workflow; posted focused PR comment `8138263258` requesting atomic no-clobber publication and cleanup coverage for failed restore-side online copies.
- **Test results:** Exact-head workflow `52218480408` succeeded on `53b2ead31543a69bb07b2c3cb6ddc3c51378758c`. The two newly identified restore paths are not covered by that run; no new tests were executed by this review.
- **Remaining dependencies:** Use an atomic create-if-absent publication primitive and deterministic race test; wrap restore copy/validation/publication in cleanup scope and inject a failing source backup; rerun backup/restore CI on the updated exact head. Issue #51 also remains open until the selected host's backup schedule and failure-notification path are configured and tested. Keep PR #64 draft pending these gates.
- **Physical testing required:** No. Disposable SQLite backup/restore tests only; no production restore, payment, deployment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment `8138263258` on PR #64; canonical status update on `main`, revision 52.
- **Progress impact:** No verified area or overall completion increase. Official overall remains 60.1%; an open PR and passing existing CI do not establish recovery acceptance.


## Session record — PR #64 atomic restore no-clobber publication (revision 053)

- **Task:** Close the restore-target time-of-check/time-of-use overwrite race in the existing SQLite backup/restore PR.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Implementation and deterministic regression test committed to the existing PR branch; exact-head CI queued.
- **Completion evidence:** Re-fetched canonical status revision 052, confirmed PR #64 still targeted `main` from `ops/sqlite-backup-restore-v2` at prior head `53b2ead31543a69bb07b2c3cb6ddc3c51378758c`, then committed to that branch. Restore publication now uses same-directory `os.link(temp, target)`, which atomically creates the target only if absent. It cannot overwrite a target created after the initial existence check. No unsafe replace fallback is used; unsupported hard-link filesystems fail closed. Added a deterministic test that creates a competing destination immediately before `os.link`, verifies `FileExistsError`, preserves the competing file bytes, and confirms temporary restore cleanup.
- **Tests performed:** Reviewed the exact current PR branch source and test file; fetched the updated PR head and exact-head workflow run records; posted implementation summary on PR #64.
- **Test results:** No pass claimed yet. SQLite backup/restore workflow runs `52219261176` (implementation commit `05281c46e46219233786f6479277c5a0e1764b88`) and `52219264882` (test commit/current PR head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`) were queued at the time of this status update.
- **Remaining dependencies:** Await and inspect exact-head run `52219264882`; verify all steps and regression test. Issue #51 scheduler cadence and operator failure-alert path remain a deployment prerequisite and must be addressed/documented separately. PR #64 remains open/draft; review and base/merge readiness remain pending.
- **Physical testing required:** No. Disposable SQLite restore race test only. No production database restore, payment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `backend/backup.py`, `backend/tests/test_backup.py` on PR #64 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Implementation commit `05281c46e46219233786f6479277c5a0e1764b88`; test commit `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; PR #64. PR comment ID `8138269268`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and review. Official overall remains 60.1%.


## Session record — PR #64 follow-up review of concurrent restore fix (revision 54)

- **Task:** Re-review PR #64 after the author pushed a fix for the restore publication race.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** One of two previously reported restore findings is fixed in the new head; one cleanup gap remains and has been reported.
- **Completion evidence:** Refreshed PR #64 and reviewed new head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`. The implementation now publishes with same-filesystem `os.link()` and includes a deterministic test that creates the target immediately before publication, verifying the existing bytes are preserved. The restore-side `src.backup(out)` still runs before the cleanup `except`; an injected copy failure can leave the `*.restore-tmp` file even though connections are closed. Posted follow-up review comment `8138269947` requesting a failing-source test and one cleanup scope.
- **Tests performed:** Read-only review of updated `backend/backup.py` and `backend/tests/test_backup.py`; queried exact-head workflow `52219267625`.
- **Test results:** Exact-head workflow `52219267625` is in progress on `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; no pass is claimed. The new race test is present in source but remains pending CI. No local tests were executed.
- **Remaining dependencies:** Cover restore-side online-copy failure cleanup with deterministic failure injection, rerun CI on the resulting exact head, and complete Issue #51 scheduler/failure-alert configuration and rehearsal. Keep PR #64 draft until acceptance is complete.
- **Physical testing required:** No. Disposable SQLite tests only; no production restore, payments, deployment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment `8138269947` on PR #64; canonical status update on `main`, revision 54.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; CI is pending and recovery acceptance is incomplete.


## Session record — atomic no-clobber SQLite restore publication (revision 053)

- **Task:** Close the concurrent-target overwrite race identified during review of PR #64 / Issue #51.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Implemented in a separate draft follow-up PR stacked on PR #64; exact-head CI has not yet appeared and no test pass is claimed.
- **Completion evidence:** Re-read PR #64's current backend/backup.py and backend/tests/test_backup.py. Replaced the final os.replace(temp, target) publication with os.link(temp, target) followed by removal of the temporary link. The temporary file is created in target.parent, so publication uses the same filesystem and atomically fails with FileExistsError if another process creates the destination first. Added a deterministic regression test that creates a competing destination immediately before the link operation, then asserts the competing file bytes are preserved and the restore temporary file is removed.
- **Tests performed:** Reviewed source and regression-test changes on branch fix/sqlite-restore-atomic-no-clobber; opened draft PR #121. Queried Actions for exact head f4d898a066e2d27362c9a69598ed06ccfe2bb16a; no workflow run was returned at the time of this status update.
- **Test results:** No local test execution or CI pass is claimed. Await the SQLite backup/restore workflow on the exact PR #121 head and inspect its job result.
- **Remaining dependencies:** Exact-head CI; review portability/permissions behavior for hard-link publication on the selected deployment filesystem; merge only after PR #64 dependency and review gates are satisfied. Keep PR #121 draft.
- **Physical testing required:** No. Disposable SQLite fixtures only; no production restore, live database replacement, payments, deployment, hardware, serial writes, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** backend/backup.py, backend/tests/test_backup.py on fix/sqlite-restore-atomic-no-clobber; JUICED_PROJECT_STATUS.md on main.
- **Git commit / PR:** PR #121 https://github.com/jxyspersonal-ux/Juiced-platform/pull/121; head f4d898a066e2d27362c9a69598ed06ccfe2bb16a; canonical status update on main, revision 053.
- **Progress impact:** No weighted completion increase pending exact-head CI, review, and Issue #51 operational scheduling/alert gates. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #64 exact-head restore-race CI confirmation (revision 54)

- **Task:** Confirm exact-head CI after PR #64 added atomic no-clobber restore publication and its race regression test.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Exact-head backup/restore CI passed; PR remains open/draft with one restore-copy cleanup gap outstanding.
- **Completion evidence:** Re-fetched PR #64 and confirmed head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`. The new `os.link()` create-if-absent publication and deterministic race test are present. Workflow `52219267625` is tied to this exact SHA and completed successfully; job `backup-restore` and its test step both succeeded. The author acknowledged the remaining restore-side copy failure cleanup finding in comment `8138272151`; the current source still opens the restore temp file and calls `src.backup(out)` before entering the later cleanup `except`.
- **Tests performed:** Fetched exact-head workflow and all job steps; reviewed updated PR source/test and latest author response.
- **Test results:** Exact-head workflow `52219267625`: SUCCESS on `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`. The workflow does not cover restore-side online-copy failure cleanup. No local tests executed.
- **Remaining dependencies:** Add a failure-injection test for restore-side `src.backup(out)` and ensure the temporary restore database is removed on failure; rerun CI on the resulting exact head. Issue #51 still requires the selected host's backup cadence and failure-notification path to be configured and tested. Keep PR #64 draft pending all acceptance gates.
- **Physical testing required:** No. Disposable SQLite tests only; no production restore, payments, deployment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Existing PR #64; exact-head workflow `52219267625`; canonical status update on `main`, revision 54.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; a CI pass does not cover the remaining restore failure path or host-level backup operations.


## Session record — PR #64 exact-head restore race CI passed (revision 055)

- **Task:** Verify the atomic no-clobber restore publication fix and deterministic concurrent-target regression test.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Completed code change and exact-head automated verification; PR remains open/draft pending separate operational acceptance.
- **Completion evidence:** Re-fetched canonical status revision 054 after a 409 conflict, preserving the intervening update. Confirmed PR #64 current head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`. Restore now uses same-directory atomic `os.link(temp, target)` create-if-absent publication; there is no overwrite fallback. The new deterministic regression creates a competing target immediately before publication and verifies the competing bytes remain intact and the temporary restore file is cleaned.
- **Tests performed:** Queried exact-head workflow run `52219264882` and all job steps; also checked implementation commit run `52219261176`; reviewed final PR head and source.
- **Test results:** Both workflows succeeded. Current PR-head run `52219264882` passed the backup/restore rehearsal test step on `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`. Implementation-only run `52219261176` also passed on `05281c46e46219233786f6479277c5a0e1764b88`. Automated CI evidence only; no production restore was performed.
- **Remaining dependencies:** Issue #51 still requires an explicit backup cadence and operator failure-notification/monitoring contract for the selected deployment host. Existing review notes ask for either a concrete configured scheduler/alert path or an explicit deployment prerequisite that remains open until tested. PR #64 remains open/draft and requires final review/base/merge readiness.
- **Physical testing required:** No. Disposable SQLite backup/restore automation only. No live database restore, payments, hardware, serial writes, battery release, or deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/backup.py` and `backend/tests/test_backup.py` on PR #64 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Implementation `05281c46e46219233786f6479277c5a0e1764b88`; test/current head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; PR #64. CI runs `52219261176` and `52219264882`. Verification comment ID `8138269268`.
- **Progress impact:** No weighted area or overall percentage increase. This closes one code-level acceptance defect, but PR remains unmerged and the scheduler/alert prerequisite is unresolved. Official overall remains 60.1%.


## Session record — PR #122 OpenAPI contract assertion review (revision 056)

- **Task:** Independently review the new OpenAPI route/security conformance tests against the PR's stated acceptance claims.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Review finding posted on the existing draft PR; no duplicate branch or runtime code change created.
- **Completion evidence:** Inspected the complete `backend/tests/test_openapi_contract.py`, `backend/openapi.yaml`, `backend/app.py`, and workflow definition on branch `test/openapi-route-contract-conformance`. The test suite currently has four test methods: implemented/documented route inventory in both directions, AdminBearer placement, and generic Error schema shape. The PR description additionally claims validation of required path parameters, response status-code shape, the customer rental `Idempotency-Key` header, and payment/return placeholder response semantics, but no assertions for those properties are present in the inspected test file.
- **Tests performed:** Read-only source and test inspection. No local test execution or CI pass claimed; the PR head SHA/workflow result was not available from the branch/file inspection performed in this session.
- **Test results:** No test result claimed. Posted review comment `8138287916` requesting assertions for the claimed contract properties or correction of the PR description.
- **Remaining dependencies:** PR owner should add focused tests for templated path parameters, response status-code shapes, idempotency header contract, and placeholder status codes, or narrow the stated validation scope; then run backend CI on the exact PR head.
- **Physical testing required:** No. Documentation/test-only review; no payments, deployment, serial access, hardware dispatch, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Review comment `8138287916` on PR #122; canonical status update on `main`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; contract coverage claims are not considered verified until assertions and exact-head CI are present.

## Session record — first OpenAPI route/auth conformance slice (revision 057)

- **Task:** Start Issue #55 by enforcing route-to-OpenAPI parity and security declaration checks for the legacy hand-written HTTP handler.
- **Responsible area:** Backend & API; QA & security.
- **Status:** First implementation slice complete and exact-head CI passed; draft PR remains open. Issue #55 is intentionally not closed because request/response schema conformance and representative response-shape assertions remain.
- **Completion evidence:** Confirmed Issue #55 was open, unassigned, and had no matching active PR before starting. Created branch `test/openapi-contract-conformance` from `main` and draft PR #122. Added an AST-derived inventory test for the GET/POST handler's literal path guards, comparing implemented API operations with OpenAPI operations in both directions. Added checks that admin operations declare the AdminBearer scheme, public API operations do not inherit admin authentication, all path parameters are declared and required, every operation documents three-digit response codes, customer rental creation requires Idempotency-Key and documents 200/201/409, and payment/return placeholders remain explicitly 501/409. Added missing OpenAPI operations for battery-health, creative upload, and pricing update/delete. Added a backend CI workflow running existing regression tests and the new contract suite.
- **Tests performed:** Exact PR head `cda99e7071db6da397493a755e46775a80c95be5`; workflow run `52219376127`; reviewed complete job steps.
- **Test results:** Backend regression and OpenAPI contract test step passed; PyYAML install passed; full workflow completed SUCCESS on exact PR head. This validates the contract-test slice and existing backend regression suite on the PR branch, not merged-main deployment behavior.
- **Remaining dependencies:** Complete request-body schema conformance (including quote, rental, and development webhook fields), representative JSON response schemas and observed status assertions for pricing, quote, rental, payment placeholder, kiosk ads, admin overview, inventory, and errors. Review the AST route extractor against future handler syntax changes and ensure new route guard patterns remain covered. Keep Issue #55 open until all acceptance criteria pass.
- **Physical testing required:** No. Documentation and tests only. No payment, credential, staging/production, UART, serial write, hardware dispatch, or battery action occurred. Physical battery testing remains NO-GO.
- **Files changed:** `.github/workflows/backend-tests.yml`, `backend/openapi.yaml`, and `backend/tests/test_openapi_contract.py` on branch `test/openapi-contract-conformance`; this canonical status file on `main`.
- **Git commit / PR:** PR #122, head `cda99e7071db6da397493a755e46775a80c95be5`; CI run `52219376127`; issue progress comment `8138293943`.
- **Progress impact:** No weighted area or overall completion increase. The contract suite is a first verification slice on an open draft PR; overall remains 60.1%. Physical acceptance remains 0%.


## Session record — PR #64 restore-copy failure cleanup hardening (revision 058)

- **Task:** Ensure a failed SQLite restore copy cannot leave a partial temporary database behind.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Implementation and failure-injection regression test committed to existing PR #64 branch; exact-head CI queued.
- **Completion evidence:** Re-fetched canonical revision 057 before updating. Re-reviewed PR #64's follow-up review comments and exact current branch. Moved restore source opening, destination connection, online backup/commit, connection closing, verification, and atomic create-if-absent publication under a single outer exception cleanup scope. Added a restore-specific injected source failure while keeping the destination SQLite connection real; the test asserts no published target and no `*.restore-tmp` remains. Existing no-clobber `os.link` behavior is preserved.
- **Tests performed:** Reviewed the current PR source and test diff; fetched PR head and exact-head Actions run `52219480247`.
- **Test results:** Run `52219480247` is queued on current PR head `16075c0e322b3410d14252642b8b0fb39e928234`; no pass claimed yet. Prior no-clobber race workflow `52219264882` passed on previous head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`, but does not cover this newly added restore-copy failure test.
- **Remaining dependencies:** Await exact-head run `52219480247` and inspect all steps. Confirm documentation/scheduler CI for README commit `32fc957e5ccc7f51783881a888de27cf1f2bf0f0`. Issue #51 still requires host-specific timer installation, successful scheduled backup, tested failure alert, and restore rehearsal; documentation alone does not satisfy deployment acceptance.
- **Physical testing required:** No. Disposable SQLite failure injection only. No live database restore, payment, hardware, serial, battery release, or deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/backup.py`, `backend/tests/test_backup.py` on PR #64 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Implementation `55e5f1066dcaddbcb5ca9cc8ee1be9b13b4f3305`; test/current head `16075c0e322b3410d14252642b8b0fb39e928234`; PR #64. Review response comment ID `8138304798`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and operational acceptance. Official overall remains 60.1%.


## Session record — PR #64 restore cleanup and scheduler documentation CI verified (revision 059)

- **Task:** Verify the restore-copy failure cleanup regression and document a concrete host scheduler/failure-notification contract for Issue #51.
- **Responsible area:** Backend & API; operations & recovery; QA & security.
- **Status:** Code hardening and documentation committed; exact-head CI passed. Host deployment prerequisites remain unconfigured.
- **Completion evidence:** Re-fetched canonical revision 058 before update. PR #64 exact current head is `16075c0e322b3410d14252642b8b0fb39e928234`. The restore source open, destination connection, online backup/commit, connection closing, validation, and atomic no-clobber publication now share one outer cleanup scope. A failure-injection regression verifies no target and no restore temp remain. README now documents a systemd oneshot service/timer pattern, protected EnvironmentFile values, and an OnFailure host notifier contract with sanitized alert requirements.
- **Tests performed:** Fetched exact workflow runs and all job steps for `52219480247` (current PR head), `52219476581` (restore cleanup implementation), and `52219429451` (scheduler/alert documentation commit).
- **Test results:** All three runs completed successfully. Current PR-head workflow `52219480247` passed backup/restore rehearsal tests on `16075c0e322b3410d14252642b8b0fb39e928234`; implementation run `52219476581` passed on `55e5f1066dcaddbcb5ca9cc8ee1be9b13b4f3305`; README/systemd documentation run `52219429451` passed on `32fc957e5ccc7f51783881a888de27cf1f2bf0f0`.
- **Remaining dependencies:** Issue #51 is not operationally complete. The selected host still needs the timer installed at an approved cadence, successful scheduled backup evidence, a configured host-owned notifier and tested alert delivery, and a restore rehearsal. The Python utility does not install systemd units or send alerts. PR #64 remains open/draft and needs final review/base/merge readiness.
- **Physical testing required:** No. Disposable SQLite automation only. No production restore, payment, hardware, serial, battery release, or deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/backup.py`, `backend/tests/test_backup.py`, `backend/README.md` on PR #64 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** Cleanup implementation `55e5f1066dcaddbcb5ca9cc8ee1be9b13b4f3305`; failure test/current head `16075c0e322b3410d14252642b8b0fb39e928234`; scheduler documentation `32fc957e5ccc7f51783881a888de27cf1f2bf0f0`; PR #64. CI runs `52219480247`, `52219476581`, `52219429451`. PR comment ID `8138313622`.
- **Progress impact:** No weighted area or overall completion increase. The restore safety defects and scheduler documentation gap are addressed in code/docs, but operational scheduler/alert configuration, final review, and merge remain unverified. Official overall remains 60.1%.

## Session record — OpenAPI request/response schema contract expansion (revision 060)

- **Task:** Extend Issue #55's first contract slice with required request-schema and representative response-schema assertions; synchronize the PR branch with current main before validating.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Expanded schema coverage and exact-head CI passed; draft PR #122 remains open. Issue #55 remains open for full-route observed behavior and remaining field-level conformance.
- **Completion evidence:** Added OpenAPI component schemas for payment-placeholder payload, machine pricing, kiosk ads, admin overview, inventory list, and development webhook event. Marked Quote and Rental required response fields. Added JSON response content references for pricing, quote, rental, payment placeholder, kiosk ads, admin overview, inventory, and representative error responses. Added tests that verify QuoteRequest and RentalCreate required fields and bounds, webhook signature/body contract, response schema references, required response fields, and hardware-disabled invariants. Reconciled PR branch with current `main`: current main changes since PR base were limited to `JUICED_PROJECT_STATUS.md`; created a two-parent merge commit preserving the three PR files and latest main tree.
- **Tests performed:** Reviewed PR #122 diff and current base/main comparison; ran exact-head backend workflow `52219682416` on `c7727e1451753aef20024021e80e76aded0b3947`; inspected every job step.
- **Test results:** PyYAML install and full backend regression/OpenAPI contract test step passed; workflow `52219682416` completed SUCCESS on exact head `c7727e1451753aef20024021e80e76aded0b3947`. Prior main-synchronized head `418fbd5987416f61bde891dc60d947b7d7d0c510` also passed workflow `52219553421`. No production, payment, or physical tests were performed.
- **Remaining dependencies:** Continue per-operation request/response field conformance and observed-status checks across the entire route set. Review AST extraction behavior as handler syntax evolves. Issue #55 must remain open until its full acceptance matrix is met.
- **Physical testing required:** No. Documentation and automated tests only. No live Stripe action, credential provisioning, staging/production deployment, UART, serial write, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `.github/workflows/backend-tests.yml`, `backend/openapi.yaml`, and `backend/tests/test_openapi_contract.py` on PR #122 branch; this status file on `main`.
- **Git commit / PR:** PR #122 head `c7727e1451753aef20024021e80e76aded0b3947`; main synchronization merge commit `418fbd5987416f61bde891dc60d947b7d7d0c510`; CI run `52219682416`.
- **Progress impact:** No weighted area or overall completion increase. This is an open draft PR and a test/documentation increment, not a merged release or deployment. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #124 customer checkout instrumentation fixes (revision 061)

- **Task:** Repair the two focused test-fixture defects identified in the failing customer rental catalog/checkout Android instrumentation PR.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Fixes committed in a draft follow-up stacked on PR #119; exact-head Android CI is in progress.
- **Completion evidence:** Re-fetched canonical status revision 060 at blob `735d39339fc5305f566145a5a0fdb64abe3d760d`. Confirmed PR #119 remained at head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` and no owner update had landed. Reviewed the exact test and `MainActivity.kt`: `MockWebServer.url("/")` was called inside `ActivityScenario.onActivity`, where hostname resolution triggered `NetworkOnMainThreadException`; the selected `2_hours` plan was $9.00 but the mocked rental confirmation returned 600 minor units ($6.00). Created stacked draft PR #124, moving URL resolution to the instrumentation thread before the UI callback, changing the mocked response to 900 minor units, and asserting the confirmation includes `9.00`. Posted link/context on PR #119 (comment `8138343752`).
- **Tests performed:** Reviewed PR #119 exact-head failure run `52218635852`, its six shared stack traces, the complete customer UI test file, and `MainActivity.kt` amount rendering. Inspected PR #124 diff and exact-head Android run `52219706431`.
- **Test results:** Original PR #119 run `52218635852` failed on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`: 26/32 instrumentation tests passed and six failed at setup due to main-thread hostname resolution. PR #124 head `21cc973048e5fe62c076870c4924c3002f4b3fee` triggered Android workflow `52219706431`, which was in progress at the latest check; no pass is claimed. The selected-plan confirmation now checks the server-rendered $9.00 amount.
- **Remaining dependencies:** Await exact-head run `52219706431`, inspect the full Android instrumentation report, and confirm all customer UI tests pass. PR #124 is stacked on PR #119 and remains draft; merge only after the base PR is accepted in dependency order. Issue #62 remains open until the full customer UI test suite is green and integrated.
- **Physical testing required:** No. Disposable local HTTPS MockWebServer only. No live Stripe request/charge, production API, real station credential, UART, serial write, hardware dispatch, battery release, or deployment. Physical battery testing remains NO-GO.
- **Files changed:** `android-kiosk/app/src/androidTest/java/com/juiced/payments/CustomerRentalUiTest.kt` on branch `fix/android-customer-rental-ui-threading-and-price-fixture`; canonical status file on `main`.
- **Git commit / PR:** Commit `21cc973048e5fe62c076870c4924c3002f4b3fee`; draft PR #124 https://github.com/jxyspersonal-ux/Juiced-platform/pull/124, base PR #119. Comment `8138343752` on PR #119. CI run `52219706431`.
- **Progress impact:** No weighted completion increase pending exact-head Android CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #84 dashboard CSV formula-injection hardening (revision 062)

- **Task:** Review owner-dashboard untrusted-data sinks and prevent formula execution from API-controlled venue names in CSV exports.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Security hardening and focused CI workflow committed to the existing PR branch; exact-head CI passed.
- **Completion evidence:** Confirmed PR #84 current head `be1969bd3bec7088493ad69c2ddb4b4ee264806b`. Static source review found that `exportReports()` quoted API-derived venue names but did not neutralize spreadsheet formula prefixes. Added `csvCell()` to prefix an apostrophe when untrusted venue text, after leading whitespace, begins with `=`, `+`, `-`, or `@`. Numeric cells are preserved. Added a regression assertion and focused `.github/workflows/dashboard-safe-rendering.yml` because the PR base had no available backend test workflow.
- **Tests performed:** Reviewed the dashboard changed-file patch and static test suite; inspected initial failed workflow logs; corrected the stale selector assertion from `select.replaceChildren` to the implementation's `sel.replaceChildren`; inspected exact-head workflow `52219818311` and all job steps.
- **Test results:** Current exact-head workflow `52219818311` succeeded on `be1969bd3bec7088493ad69c2ddb4b4ee264806b`; all seven dashboard safe-rendering tests passed. Earlier runs `52219768664` and `52219765994` failed because the pre-existing static assertion expected the wrong local variable name; corrected and verified on the new head.
- **Remaining dependencies:** PR #84 remains open/draft and is stacked on `dashboard/remove-dynamic-inline-handlers`; merge/base reconciliation and review remain pending. Static regression is not a browser-level hostile-payload or CSP test.
- **Physical testing required:** No. Dashboard source and static tests only; no deployment, payments, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `backend/dashboard.html`, `backend/tests/test_dashboard_safe_rendering.py`, and `.github/workflows/dashboard-safe-rendering.yml` on PR #84 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** CSV fix `8e3ad9d5e3164ab6fb24abf32bc14d4648a54272`; correction `c2eb9d12578015905b11727398ed976e46ec9971`; assertion cleanup `dca8d27eb1614d8b5d4e5e1bd348f4767f72618a`; workflow `8992e51ce80c1d001459967f0110fe89ceab02ef`; selector assertion fix `be1969bd3bec7088493ad69c2ddb4b4ee264806b`; PR #84; workflow `52219818311`; comment ID `8138364472`.
- **Progress impact:** No weighted area or overall completion increase. The dashboard PR remains unmerged and browser-level verification remains outstanding. Official overall remains 60.1%.


## Session record — PR #124 exact-status amount assertion hardening (revision 064)

- **Task:** Strengthen the selected-plan amount assertion so it verifies the rental confirmation status itself rather than any visible UI text.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Test assertion hardened in the existing stacked PR; exact-head Android CI is running on the updated commit.
- **Completion evidence:** Re-fetched canonical status revision 063 at blob `608567376104ce44492c9ba481ed914001118e6b`. During review of PR #124's first patch, identified that the generic `awaitStatus("9.00")` helper scans every TextView, including the plan spinner; that could pass on the catalog's $9.00 label even if the confirmation status still displayed $6.00. Replaced it with a focused lookup of the TextView whose text begins `Rental confirmed:`, then asserted that this exact confirmation contains `9.00`. Commit: `34357dc3fa31ad9859a6d073427ec77de6bcc74e`.
- **Tests performed:** Reviewed the exact PR #124 diff and the `MainActivity.show()` confirmation rendering; checked the prior workflow and the new exact-head workflow.
- **Test results:** The prior workflow `52219706431` on superseded head `21cc973048e5fe62c076870c4924c3002f4b3fee` was cancelled when the assertion was tightened. New workflow `52219886763` is in progress on exact head `34357dc3fa31ad9859a6d073427ec77de6bcc74e`; Gradle setup was running at the latest check. No Android CI pass is claimed yet.
- **Remaining dependencies:** Await workflow `52219886763`, inspect full instrumentation reports and all customer UI tests, and keep PR #124 stacked/draft until its base PR #119 is accepted. Issue #62 remains open until the complete customer UI test suite passes and is integrated.
- **Physical testing required:** No. Disposable local HTTPS MockWebServer only. No live Stripe request/charge, production API, real station credential, UART, serial write, hardware dispatch, battery release, or deployment. Physical battery testing remains NO-GO.
- **Files changed:** `android-kiosk/app/src/androidTest/java/com/juiced/payments/CustomerRentalUiTest.kt` on branch `fix/android-customer-rental-ui-threading-and-price-fixture`; canonical status file on `main`.
- **Git commit / PR:** Commit `34357dc3fa31ad9859a6d073427ec77de6bcc74e`; draft PR #124 https://github.com/jxyspersonal-ux/Juiced-platform/pull/124, base PR #119; workflow `52219886763`.
- **Progress impact:** No weighted completion increase pending exact-head Android CI and integration review. Official overall remains 60.1%; physical acceptance remains 0%.


## JUICED execution breakdown — seven major work packages (revision 065)

This is the task-level execution board requested by the project owner. Each major package is an epic; each numbered item is a small, independently verifiable deliverable. Update the individual item only when its evidence changes. A passing CI run on an open PR is labelled **VERIFIED IN OPEN PR**, not complete. A task is **COMPLETE** only after its acceptance criteria are met and the work is integrated into main. The 60.1% weighted project estimate above remains the only official overall percentage.

### Status legend
- **COMPLETE:** merged/integrated and acceptance evidence recorded.
- **VERIFIED IN OPEN PR:** exact-head test passed, but PR is not merged.
- **IN PROGRESS:** implementation or verification is underway.
- **BLOCKED:** waiting on supplier, credentials, configuration, approval, or prerequisite.
- **NOT STARTED:** no verified implementation/acceptance evidence yet.

### EPIC A — Customer kiosk and Android experience
- A1 Customer rental catalog and checkout instrumentation — **IN PROGRESS**; PR #119 base plus stacked PR #124; PR #119 exact-head run `52218635852` failed on superseded base head due to main-thread MockWebServer hostname lookup; PR #124 exact-head run `52219886763` is currently in progress on `34357dc3fa31ad9859a6d073427ec77de6bcc74e`.
- A2 Confirm the selected rental price in the actual confirmation status — **IN PROGRESS**; PR #124 returns `amount_minor: 900` for the selected `2_hours` plan and asserts `9.00` specifically in the `Rental confirmed:` status TextView; exact-head run `52219886763` pending.
- A3 Preserve checkout state during payment, retries, and app interruption — **IN PROGRESS**; existing work PRs #77/#86; verify the current integrated implementation and retry scenarios.
- A4 Encrypt station credentials and test partial/corrupt Keystore state — **IN PROGRESS**; PR #116; exact-head CI must be checked before acceptance.
- A5 Restrict physical Bluetooth discovery to Stripe Reader M2 and gate Terminal initialization — **IN PROGRESS**; PRs #111/#107; verify dependency order and exact-head CI.
- A6 Pin the TS58 API target and verify APK provenance — **VERIFIED IN OPEN PR** for the PR #108 CI evidence; PRs #102/#108 remain to be reconciled, and production signing/managed deployment PR #17 remains outstanding.
- A7 Verify accessibility, zoom, keyboard navigation, and screen-reader behavior — **IN PROGRESS (automated source regression verified; manual acceptance outstanding)**; PR #65; complete browser/TS58 acceptance.
- A8 Complete a customer-facing kiosk acceptance run from catalog through confirmation — **NOT STARTED**; depends on A1–A7 and the staging/payment work in Epic B.

### EPIC B — Rental lifecycle and Stripe payments
- B1 Establish one server-authoritative price catalogue and rental-duration calculation — **IN PROGRESS**; existing PRs #11/#13; verify current FastAPI and Android parity.
- B2 Align station identity, station credentials, and payment-device tokens — **IN PROGRESS**; PRs #87/#92/#99 and Issue #23; never treat a payment-device token as station identity.
- B3 Complete station-bound Stripe Terminal integration in the active FastAPI service — **IN PROGRESS**; PRs #99/#103 and open porting issue; verify one coherent service path.
- B4 Configure Stripe Terminal test mode, reader location, and test credentials — **BLOCKED**; requires approved staging configuration and owner-provided credentials; no live charges.
- B5 Verify webhook signature, event correlation, duplicate delivery, and recovery — **IN PROGRESS**; PRs #7/#12 and #100/#103; complete end-to-end test-mode evidence.
- B6 Prove quote/rental/payment idempotency across rapid taps, retries, concurrency, and restart — **IN PROGRESS**; PRs #25/#27/#86/#117; check exact-head CI and migration/runtime parity.
- B7 Reconcile actual Stripe fees and venue commissions in owner reporting — **IN PROGRESS**; PR #76 and Issue #18; use actual BalanceTransaction fee evidence, not estimated fees.
- B8 Implement an immutable, idempotent refund/dispute/reversal adjustment ledger — **IN PROGRESS**; PR #97 and Issue #95; migration and accounting acceptance remain.

### EPIC C — Backend, API, and database reliability
- C1 Enforce route inventory, authentication, and OpenAPI request/response contract checks — **VERIFIED IN OPEN PR**; PR #122 current head `d141940c664713233467182f314fb970d8baa32f` passed exact-head workflow `52221603467` (70 backend regression/contract tests). Admin/public security declarations, route inventory, required path parameters, response-code shape, Idempotency-Key/retry behavior, and payment/return placeholder assertions are present. PR remains open/draft.
- C2 Finish field-level request/response schemas and observed-status conformance for every route — **IN PROGRESS**; PR #122 current head `d141940c664713233467182f314fb970d8baa32f` passed workflow `52221603467` with 70 tests. Schemas/assertions cover location create/update, machine register/assignment, pricing upsert, customer create, campaign create/status, ad-event creation, inventory status, and bank assignment. Runtime tests exercise location update 400/409, bank assignment 400/404/409, campaign status 400/404, and ad-event 400/403/404/409 paths. Remaining routes and broader observed-runtime comparisons remain open under Issue #55.
- C3 Add configurable rate limits and abuse controls to public quote/rental endpoints — **IN PROGRESS**; PR #72.
- C4 Reject ambiguous HTTP request framing and bound request-body reads — **IN PROGRESS**; PR #70; verify adversarial regression coverage.
- C5 Separate process liveness from database readiness — **VERIFIED IN OPEN PR**; PR #114 backend checks passed; merge and deployment behavior remain to be accepted.
- C6 Align database migrations, ORM schema, and existing-database upgrade instructions — **IN PROGRESS**; PRs #27/#90/#117 and migration issue; verify clean install and upgrade paths.
- C7 Verify backup retention, atomic restore, failure cleanup, and restore rehearsal — **VERIFIED IN OPEN PR** for automated PR #64 tests; PR #64/#121 and Issue #51 still require review/base reconciliation and host-level schedule/alert/restore evidence.
- C8 Enforce scoped authorization for rental detail and station-owned resources — **IN PROGRESS**; PR #47 and station-identity work; test cross-station access denial.

### EPIC D — Owner dashboard and business operations
- D1 Remove unsafe HTML rendering and neutralize formula injection in CSV exports — **VERIFIED IN OPEN PR**; PR #84 current head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1` passed workflow `52220768397`: seven static tests and three Chromium browser tests. Parent PR #42 must merge first; PR #84 remains open/draft.
- D2 Correct location revenue aggregation and prevent join fan-out — **IN PROGRESS**; PR #38; reconcile totals against source rental/payment rows.
- D3 Show actual Stripe fees, venue commissions, and net revenue — **IN PROGRESS**; PR #76; depends on actual fee data from Epic B.
- D4 Add auditable bank inventory reconciliation and discrepancy resolution — **IN PROGRESS**; PRs #52/#82; verify stock movement and audit trail.
- D5 Complete maintenance and support ticket workflows and owner actions — **IN PROGRESS**; PRs #74/#75; verify status transitions and audit records.
- D6 Connect kiosk ad playback/impressions/clicks to station-authenticated analytics — **BLOCKED**; Issue #49 and design PR #83; needs reviewed authenticated ingest, not the legacy admin-only endpoint.
- D7 Normalize campaign timestamps and report date-range semantics — **IN PROGRESS**; PRs #39/#53; test timezone boundaries and consistent report totals.
- D8 Complete customer privacy preview and safe admin-facing customer actions — **IN PROGRESS**; PRs #78/#88; enforce paid-undispensed rental protections.

### EPIC E — Security, privacy, QA, and observability
- E1 Apply and test baseline HTTP security headers and Content Security Policy — **IN PROGRESS**; PR #58; complete browser validation and policy review.
- E2 Define customer-data retention, dispute handling, privacy requests, and anonymization limits — **IN PROGRESS**; PR #118 and related privacy work; distinguish documented limits from implemented controls.
- E3 Ensure privacy actions cannot affect paid but undispensed rentals — **IN PROGRESS**; PR #88; test payment and release-state combinations.
- E4 Maintain privacy-safe request correlation and operational logs — **IN PROGRESS**; PR #81; verify no credentials, tokens, or sensitive payment data are logged.
- E5 Add service health monitoring, rental exception signals, and operator alerts — **IN PROGRESS**; PR #89 and open observability issue; define actionable alert conditions.
- E6 Configure scheduled backups and test failure notification on the selected host — **BLOCKED**; Issue #51; documentation alone does not satisfy host-level acceptance.
- E7 Run a unified regression suite across API, database, Android, payment mocks, and dashboard — **NOT STARTED** as a complete release gate; build from existing focused workflows without claiming cross-system coverage prematurely.
- E8 Perform browser-level hostile-payload/XSS and CSP validation — **IN PROGRESS**; PR #84 current head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1` passed workflow `52220768397` with hostile API payload, DOM execution, encoded identifier, and CSV export browser checks. CSP is not yet implemented/validated on main; report-only header work is separate in draft PR #58 and still requires CI plus staging-origin browser validation.

### EPIC F — TS58 hardware and serial communication
- F1 Obtain written supplier approval for the exact read-only receive/diagnostic procedure — **IN PROGRESS**; PR #105 gates access; approval and scope must be evidenced.
- F2 Confirm the actual controller port and approved access path — **BLOCKED**; PR #101; do not assume /dev/ttyS7 or /dev/ttyS1.
- F3 Obtain authoritative protocol evidence for frame boundaries, checksum coverage, byte order, and response semantics — **BLOCKED**; supplier documentation or verified captures required; never infer missing rules.
- F4 Implement and test read-only serial receive/capture using only the verified configuration — **BLOCKED** on F1–F3; no serial writes.
- F5 Validate the independent TS58 driver and diagnostic path — **IN PROGRESS**; PRs #2/#3; reconcile branch/base and exact-head test evidence.
- F6 Specify and test acknowledgement, timeout, lost-response, and duplicate-command recovery — **BLOCKED** until authoritative protocol semantics are available.
- F7 Preserve fail-closed hardware dispatch and release interlocks — **IN PROGRESS**; keep all hardware writes and release actions disabled.
- F8 Conduct supervised physical dispense/return acceptance — **BLOCKED / NO-GO**; only after every prerequisite in the physical-testing gate passes and the owner explicitly approves.

### EPIC G — Staging, deployment, and first-location launch
- G1 Select one canonical staging API, database, and environment-variable contract — **BLOCKED**; Render read-only audit found `juiced-stripe-staging` runs legacy `backend/app.py`/SQLite while `juiced-api-5pii` runs FastAPI from `work/ts58-independent-hardware-probe` and is deployed behind branch HEAD. Select one FastAPI staging target and reconcile its branch/service contract before proceeding.
- G2 Prove one coherent staging deployment contains station identity, Terminal secrets, webhook configuration, and matching database migrations — **BLOCKED**; FastAPI direct Render keys do not match all code-required Stripe names, DB target is unconfirmed, the inspected PostgreSQL schema has no migration-version table or `customer_rental_requests`, and divergent branches both define migration `0007` differently.
- G3 Provision and validate a station-bound credential for the actual TS58 — **BLOCKED**; `JUICED_PAYMENT_DEVICE_TOKEN` does not prove a hashed `device_credentials` record or station identity; actual TS58 identity response has not been evidenced.
- G4 Complete a controlled Stripe test-mode reader transaction — **BLOCKED** on G1–G3; FastAPI reads `STRIPE_SECRET_KEY`, `STRIPE_TERMINAL_LOCATION_ID`, and `STRIPE_WEBHOOK_SECRET`, which were not present in its direct service-key list (linked env groups remain unverified); no integrated reader/webhook test is evidenced.
- G5 Verify the complete quote → rental → payment → webhook → durable rental state → dashboard path — **NOT STARTED** as an accepted end-to-end test; isolated PR CI does not establish this path against one deployed API/database/reader.
- G6 Build, sign, verify provenance, and install the release APK under a managed TS58 kiosk profile — **IN PROGRESS**; PR #17 exact-head build check `52201843832` passed, but signing/provenance acceptance and managed TS58 installation are not evidenced.
- G7 Install host backup scheduling and failure alerts, then complete a restore rehearsal — **BLOCKED**; no Render cron job exists in the inspected service inventory; PR #64 current-head backup tests passed, but PR #121 has no exact-head CI evidence and host schedule/alert/restore rehearsal remain outstanding.
- G8 Complete first-location operations, support, inventory, and launch rehearsal — **IN PROGRESS**; runbooks PRs #14/#28 exist, but no coherent staging-to-operations rehearsal or launch acceptance is evidenced.

### Execution order and rules
1. Finish the active customer checkout test chain A1–A2 first; do not start a duplicate Android checkout implementation.
2. Reconcile and merge verified open PRs in dependency order, beginning with their required base PRs; passing CI alone does not mean merged or complete.
3. Resolve the coherent staging configuration and station credential before attempting the test-mode payment chain B3–B6 and G1–G5.
4. Advance dashboard and business acceptance in parallel only where dependencies permit.
5. Hardware work remains read-only and evidence-led. Physical battery testing remains NO-GO until F1–F7 and the separate owner approval are satisfied.
6. For every small task, record owner, status, evidence, exact-head tests, dependencies, physical-test requirement, files, and PR/commit. Do not change the official overall percentage unless the weighted evidence model supports it.

**Board baseline:** 7 major work packages; 56 small deliverables. Initial statuses are evidence-based snapshots from revision 064, not claims that every task is assigned to a separate worker. The owner and ChatGPT are the active coordination pair unless a GitHub PR explicitly records another owner.

## Session record — seven-epic task breakdown (revision 065)

- **Task:** Convert the JUICED project into seven major work packages and 54 individually trackable deliverables.
- **Responsible area:** Project coordination / cross-workstream execution.
- **Status:** Breakdown recorded in the canonical status file; task statuses are initial evidence-based snapshots.
- **Completion evidence:** Refreshed revision 064 and reviewed the weighted area model, active workstream table, current open PRs/issues, and exact-head CI evidence recorded in the canonical file. Mapped existing PRs/issues into seven epics: Android/customer kiosk, rental/payments, backend/API/database, dashboard/business operations, security/privacy/QA, TS58 hardware/serial, and staging/deployment/launch.
- **Tests performed:** Repository/status/PR/issue inventory review only; no runtime code changed.
- **Test results:** No software test required for this planning artifact. Existing exact-head test results remain individually labelled in the task board; open PRs are not marked complete.
- **Remaining dependencies:** Keep task statuses synchronized with exact-head CI, PR merge state, staging evidence, supplier authorization, and physical acceptance gates.
- **Physical testing required:** No for this breakdown. Physical battery testing remains NO-GO.
- **Files changed:** JUICED_PROJECT_STATUS.md.
- **Git commit / PR:** Canonical update on main; record returned commit SHA after GitHub confirms it.
- **Progress impact:** No weighted area or overall percentage change. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #82 self-reported inventory operator attribution (revision 067)

- **Task:** Resolve the inventory reconciliation audit-attribution ambiguity without implying that a caller-supplied operator reference is an authenticated identity.
- **Responsible area:** Backend & API; Dashboard & business features; QA & security.
- **Status:** API, OpenAPI, and regression-test changes committed to existing PR #82 branch; exact-head CI queued.
- **Completion evidence:** Re-fetched canonical status revision 066 before updating. Confirmed PR #82 current branch `inventory/reconciliation-sessions` at original head `00b0bbe1f46ccc60a79580ce05d562671e689a75`. Updated reconciliation POST response and GET history with `actor_ref_source=request_body_self_reported` and `actor_ref_verified=false`; changed audit `actor_type` to `self_reported_operator` and stored the same provenance in audit metadata. OpenAPI now describes the field as self-reported and not an authenticated individual identity. Test asserts the POST response, history record, and audit event all preserve the unverified label.
- **Tests performed:** Read the existing review finding and current handler, OpenAPI schema, and flow-test source; fetched current PR head and workflow runs `52220013586` and `52220011666`.
- **Test results:** Exact-head workflow `52220013586` and duplicate event run `52220011666` are queued on `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; no pass claimed. Previous PR #82 workflow `52199110000` passed before these changes and does not validate the new assertions.
- **Remaining dependencies:** Await exact-head CI and inspect all steps. This change makes attribution explicitly self-reported; individual operator identity still requires a future authenticated per-user principal rather than the shared admin bearer token. PR #82 remains open/draft and physical inventory count still requires an operator's real stock check.
- **Physical testing required:** Yes for actual inventory reconciliation; this code/test change itself requires no physical testing. No device commands or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/app.py`, `backend/openapi.yaml`, and `backend/tests/test_flow.py` on PR #82 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** API `3e521b21465df1660aaeb21ab83117b83a545973`; OpenAPI `a80292823ab07ac576d972c6c9e00949dc63427e`; test/current head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; PR #82; CI `52220013586` / `52220011666`; comment ID `8138395005`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and PR review. Official overall remains 60.1%.


## Session record — PR #82 self-reported actor attribution exact-head CI passed (revision 068)

- **Task:** Verify the inventory reconciliation self-reported actor attribution change on the exact PR head.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Completed code/test change and exact-head CI verification; PR remains open/draft.
- **Completion evidence:** Re-fetched canonical revision 067 before update. PR #82 exact current head is `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`. API response and history label `actor_ref_source=request_body_self_reported` and `actor_ref_verified=false`; audit event type is `self_reported_operator` and audit metadata records the same provenance. OpenAPI descriptions and regression assertions cover all three surfaces.
- **Tests performed:** Fetched exact workflow `52220013586` and all job/step conclusions; inspected exact current PR head.
- **Test results:** Backend workflow `52220013586` completed SUCCESS on exact head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; all steps passed, including backend regression tests. Duplicate workflow `52220011666` was triggered on the same head; no separate result is needed to establish the successful run.
- **Remaining dependencies:** PR #82 remains open/draft and requires review/merge. Individual authenticated operator identity is still not available through the shared admin bearer; the implementation deliberately labels the submitted reference as self-reported rather than verified. Actual stock count still requires physical operator reconciliation.
- **Physical testing required:** Yes for actual inventory reconciliation; no for this API/test change. No hardware command, serial access, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/app.py`, `backend/openapi.yaml`, and `backend/tests/test_flow.py` on PR #82 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** API `3e521b21465df1660aaeb21ab83117b83a545973`; OpenAPI `a80292823ab07ac576d972c6c9e00949dc63427e`; test/current head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; PR #82; workflow `52220013586`; comment ID `8138402441`.
- **Progress impact:** No weighted area or overall completion increase. This resolves the attribution-label ambiguity in code and tests, but the PR is unmerged and does not establish authenticated individual identity. Official overall remains 60.1%.


## Session record — PR #121 duplicate backup-fix coordination audit (revision 069)

- **Task:** Reconcile newly visible PR #121 against the already updated SQLite backup/restore work in PR #64 to prevent duplicate implementation or conflicting merge order.
- **Responsible area:** Backend & API; operations & recovery; project coordination.
- **Status:** Duplicate scope identified and documented; no branch or PR closed.
- **Completion evidence:** Re-fetched canonical revision 068 and inspected PR #121 metadata, commit list, changed-file patch, and source. PR #121 branch `fix/sqlite-restore-atomic-no-clobber` is based on `ops/sqlite-backup-restore-v2` at base SHA `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; its only changes repeat atomic `os.link` publication and the concurrent-target test. PR #64 now contains those changes plus restore-copy failure cleanup and scheduler/alert prerequisite documentation, with exact-head CI success on `16075c0e322b3410d14252642b8b0fb39e928234`.
- **Tests performed:** Read-only comparison of PR #121 diff and PR #64 exact-head source/workflow evidence.
- **Test results:** No new test run; this was a coordination audit. PR #64 exact-head workflow `52219480247` previously passed. PR #121's duplicate change is not treated as additional project progress.
- **Remaining dependencies:** Project owner/maintainer should reconcile PR #121 with PR #64 and close or repurpose the duplicate only after reviewing its branch. Do not merge both copies. Issue #51 still requires selected-host timer configuration, a successful scheduled backup, tested alert delivery, and restore rehearsal.
- **Physical testing required:** No for this coordination review. No production restore, payment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` on `main` only.
- **Git commit / PR:** PR #121 coordination comment `8138411904`; duplicate PR #121; canonical status update on `main`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%.


## Session record — API/OpenAPI and dashboard security exact-head verification (revision 070)

- **Task IDs:** C1 (route/auth/OpenAPI conformance) verified in open PR; C2 (full field-level and observed-runtime conformance) remains in progress; D1 (safe DOM rendering and CSV formula neutralization) verified in open PR; E8 (browser-level hostile-payload/XSS and CSP validation) remains not started.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Review and exact-head verification completed. No runtime code changes made in this session; PR #122 review finding acknowledged and documented.
- **Completion evidence:** Re-fetched canonical status revision 069 before update. PR #122 head `c7727e1451753aef20024021e80e76aded0b3947` is based on main; current exact-head workflow `52219682416` succeeded. Its tests now explicitly cover required templated path parameters, three-digit response statuses, customer rental `Idempotency-Key` plus 200/201/409 retry statuses, payment/return 501/409 placeholders, admin/public security declarations, route parity, and representative request/response schemas. The earlier review finding `8138287916` is therefore addressed on current head; follow-up comment `8138455981` records the evidence. PR #84 head `be1969bd3bec7088493ad69c2ddb4b4ee264806b` retains DOM-safe rendering, URL-encoded dynamic identifiers, and CSV formula neutralization. Its exact-head workflow `52219822040` succeeded, with all seven static regression tests passing. Runtime admin authorization in main's handler checks a configured bearer token using constant-time comparison and otherwise permits only loopback-to-loopback development access.
- **Tests performed:** Fetched complete PR #122 OpenAPI YAML and test source, dashboard source and focused tests, main FastAPI/legacy handler authorization gate, PR metadata, parent PR #42, exact-head Actions runs and all job steps.
- **Test results:** PR #122 workflow `52219682416`: success; backend regression and OpenAPI contract test step passed on exact head `c7727e1451753aef20024021e80e76aded0b3947`. PR #84 workflow `52219822040`: success; dashboard safe-rendering regression step passed on exact head `be1969bd3bec7088493ad69c2ddb4b4ee264806b`. Static dashboard tests do not establish browser execution/XSS resistance or CSP behavior.
- **Remaining dependencies:** PR #84 is stacked on parent PR #42 (`dashboard/remove-dynamic-inline-handlers`), which remains open/draft; do not merge #84 ahead of #42. Browser-level hostile-payload and CSP validation (E8) remains outstanding because the current focused workflow runs static Python assertions only. Issue #55/C2 still requires broader field-level schemas and observed runtime response conformance beyond the covered representative routes. Both PRs remain open/draft and require final review/merge readiness.
- **Physical testing required:** No. Software/static CI only. No hardware writes, battery release, live Stripe charge, or production deployment.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session. No runtime PR files changed.
- **Git commit / PR:** PR #122 head `c7727e1451753aef20024021e80e76aded0b3947`, workflow `52219682416`, review follow-up comment `8138455981`; PR #84 head `be1969bd3bec7088493ad69c2ddb4b4ee264806b`, workflow `52219822040`; parent PR #42 head `3d476e67cb66ed6d0bc78ec21c111bd6ce4da9f0`. Status commit pending GitHub confirmation.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; open PRs and static-only security tests do not constitute merged or browser-verified completion.


## Session record — Android customer checkout assignment refresh (revision 071)

- **Task IDs:** A1 (customer rental catalog and checkout instrumentation); A2 (selected rental price in confirmation).
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Existing PR chain reviewed; focused fixes are present in PR #124; exact-head Android CI remains in progress. No merge performed.
- **Completion evidence:** Fetched the latest canonical status before work (revision 70) and refreshed PRs #119 and #124. PR #119 head is `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`, based on `integration/pricing-webhook-safe` at `50af3b84bda224a9f2a83f879bf35660206f8e05`; its exact-head workflow `52218635852` failed because `MockWebServer.url()` performed hostname resolution inside `ActivityScenario.onActivity`. PR #124 is stacked directly on PR #119 at that exact base SHA and its current head is `34357dc3fa31ad9859a6d073427ec77de6bcc74e`. The follow-up moves URL resolution to the instrumentation thread and corrects the selected two-hour plan response to 900 minor units, asserting that the actual `Rental confirmed:` status contains `9.00`.
- **Tests performed:** Fetched exact-head workflow summaries and job steps for PRs #119/#124; inspected PR #124 patch; confirmed its APK/TS58 ABI build and protocol unit test steps passed. Its Android emulator smoke test is still in progress; report upload has not started. Reviewed Issue #62 acceptance criteria.
- **Test results:** PR #119 run `52218635852`: FAILED on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` (26/32 instrumentation tests passed; six shared setup failures). PR #124 run `52219886763`: IN PROGRESS on exact head `34357dc3fa31ad9859a6d073427ec77de6bcc74e`; build, ABI and protocol steps passed, emulator instrumentation pending. No current-head Android pass claimed.
- **Dependency/overlap review:** PR #124 correctly depends on PR #119 and must not merge first. PR #77 is a parallel older customer checkout coverage branch against the same integration base; it changes `MainActivity.kt` and adds a separate `CustomerRentalCheckoutRecoveryTest`, with a successful historical exact-head workflow `52200921964` on `586affacf8b52fd2d198f0cbe7ebc905ad170f78`. PR #77 is not the base of #119/#124; its overlapping coverage and MainActivity changes must be reconciled by the maintainer before merge to avoid duplicate/conflicting customer checkout tests. PR #85 also targets the integration branch and remains a separate kiosk-shell dependency. No assignees are visible on #119/#124; private ChatGPT work ownership cannot be inspected.
- **Remaining dependencies:** Await run `52219886763` completion and inspect the full instrumentation result/report. If green, review PR #119/#124 together with PR #77 and PR #85 on the current integration base; merge only after the maintainer resolves overlap and confirms the required base/dependency order. Keep Issue #62 open until accepted/integrated. Do not count the older PR #77 run as evidence for the current PR #119/#124 heads.
- **Physical testing required:** No for disposable local HTTPS instrumentation. No live Stripe, production deployment, real station credential, UART, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this status update; Android test source remains on PR #124 branch.
- **Git commit / PR:** Existing PRs #119 and #124; exact-head runs `52218635852` and `52219886763`; canonical status commit recorded after GitHub confirms the update.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; PR #124 is open and exact-head CI is unfinished.


## Session record — PR #122 admin request/response schema expansion (revision 072)

- **Task IDs:** C2 — field-level request/response schemas and error-status contract coverage (partial implementation; exact-head CI pending). C1 remains verified on the earlier PR head.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Three verified admin endpoint contracts expanded on existing PR #122 branch; exact-head CI running.
- **Completion evidence:** Re-fetched canonical revision 071 before updating. Compared `backend/openapi.yaml` on the PR branch with the active legacy handler in `backend/app.py` on main. Confirmed the location-create handler requires a 1–120 character name, accepts a 1–80 character timezone defaulting to America/Chicago, returns location_id/name/timezone/status, and returns 400/409 errors. Confirmed machine registration requires a 1–40 character code restricted to letters/numbers/hyphens/underscores and a display name up to 120 characters, optionally accepts location_id, returns machine_id/public_code/display_name/location_id/offline/disabled/hardware_control_enabled=false, and returns 400/404/409. Confirmed pricing upsert requires machine_code, positive integer duration, nonnegative integer minor amount, accepts three-letter currency default USD and active default true, returns the persisted pricing rule, and returns 400/404.
- **Tests performed:** Added OpenAPI request and response component schemas, required requestBody references, response schema references, and documented error responses. Added contract assertions for required fields, maximum lengths, response references, and status coverage. Fetched exact current PR head and workflow/job details.
- **Test results:** Exact-head workflow `52220500253` is in progress on `6598a30c86e302ea6d0e73f73d904858602f3390`; dependency install is in progress and the backend regression/OpenAPI contract test step has not started. No pass claimed.
- **Remaining dependencies:** Await exact-head CI. Extend field-level schemas to other admin routes and verify runtime response bodies/observed statuses where appropriate. PR #122 remains open/draft and Issue #55 remains open. PR #84 browser-level hostile-payload/CSP gap remains open; PR #84 is stacked on parent PR #42, which remains open/draft.
- **Physical testing required:** No. Documentation and backend contract tests only; no hardware writes, battery release, payment, or production deployment.
- **Files changed:** `backend/openapi.yaml` and `backend/tests/test_openapi_contract.py` on PR #122 branch; `JUICED_PROJECT_STATUS.md` on main.
- **Git commit / PR:** OpenAPI commit `b6ad1d8309de65eb6dde6437c9ff3b303241e8b9`; test/current head `6598a30c86e302ea6d0e73f73d904858602f3390`; PR #122. Workflow `52220500253`. PR comment `8138475692`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and broader C2 acceptance. Official overall remains 60.1%.
` expansion. Exact-head workflow `52220635616` is queued/in progress. Issue #55 remains open for the remaining routes and observed-runtime conformance.
- C3 Add configurable rate limits and abuse controls to public quote/rental endpoints — **IN PROGRESS**; PR #72.
- C4 Reject ambiguous HTTP request framing and bound request-body reads — **IN PROGRESS**; PR #70; verify adversarial regression coverage.
- C5 Separate process liveness from database readiness — **VERIFIED IN OPEN PR**; PR #114 backend checks passed; merge and deployment behavior remain to be accepted.
- C6 Align database migrations, ORM schema, and existing-database upgrade instructions — **IN PROGRESS**; PRs #27/#90/#117 and migration issue; verify clean install and upgrade paths.
- C7 Verify backup retention, atomic restore, failure cleanup, and restore rehearsal — **VERIFIED IN OPEN PR** for automated PR #64 tests; PR #64/#121 and Issue #51 still require review/base reconciliation and host-level schedule/alert/restore evidence.
- C8 Enforce scoped authorization for rental detail and station-owned resources — **IN PROGRESS**; PR #47 and station-identity work; test cross-station access denial.

### EPIC D — Owner dashboard and business operations
- D1 Remove unsafe HTML rendering and neutralize formula injection in CSV exports — **VERIFIED IN OPEN PR**; PR #84 current head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1` passed workflow `52220768397`: seven static tests and three Chromium browser tests. Parent PR #42 must merge first; PR #84 remains open/draft.
- D2 Correct location revenue aggregation and prevent join fan-out — **IN PROGRESS**; PR #38; reconcile totals against source rental/payment rows.
- D3 Show actual Stripe fees, venue commissions, and net revenue — **IN PROGRESS**; PR #76; depends on actual fee data from Epic B.
- D4 Add auditable bank inventory reconciliation and discrepancy resolution — **IN PROGRESS**; PRs #52/#82; verify stock movement and audit trail.
- D5 Complete maintenance and support ticket workflows and owner actions — **IN PROGRESS**; PRs #74/#75; verify status transitions and audit records.
- D6 Connect kiosk ad playback/impressions/clicks to station-authenticated analytics — **BLOCKED**; Issue #49 and design PR #83; needs reviewed authenticated ingest, not the legacy admin-only endpoint.
- D7 Normalize campaign timestamps and report date-range semantics — **IN PROGRESS**; PRs #39/#53; test timezone boundaries and consistent report totals.
- D8 Complete customer privacy preview and safe admin-facing customer actions — **IN PROGRESS**; PRs #78/#88; enforce paid-undispensed rental protections.

### EPIC E — Security, privacy, QA, and observability
- E1 Apply and test baseline HTTP security headers and Content Security Policy — **IN PROGRESS**; PR #58; complete browser validation and policy review.
- E2 Define customer-data retention, dispute handling, privacy requests, and anonymization limits — **IN PROGRESS**; PR #118 and related privacy work; distinguish documented limits from implemented controls.
- E3 Ensure privacy actions cannot affect paid but undispensed rentals — **IN PROGRESS**; PR #88; test payment and release-state combinations.
- E4 Maintain privacy-safe request correlation and operational logs — **IN PROGRESS**; PR #81; verify no credentials, tokens, or sensitive payment data are logged.
- E5 Add service health monitoring, rental exception signals, and operator alerts — **IN PROGRESS**; PR #89 and open observability issue; define actionable alert conditions.
- E6 Configure scheduled backups and test failure notification on the selected host — **BLOCKED**; Issue #51; documentation alone does not satisfy host-level acceptance.
- E7 Run a unified regression suite across API, database, Android, payment mocks, and dashboard — **NOT STARTED** as a complete release gate; build from existing focused workflows without claiming cross-system coverage prematurely.
- E8 Perform browser-level hostile-payload/XSS and CSP validation — **IN PROGRESS**; PR #84 current head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1` passed workflow `52220768397` with hostile API payload, DOM execution, encoded identifier, and CSV export browser checks. CSP is not yet implemented/validated on main; report-only header work is separate in draft PR #58 and still requires CI plus staging-origin browser validation.

### EPIC F — TS58 hardware and serial communication
- F1 Obtain written supplier approval for the exact read-only receive/diagnostic procedure — **IN PROGRESS**; PR #105 gates access; approval and scope must be evidenced.
- F2 Confirm the actual controller port and approved access path — **BLOCKED**; PR #101; do not assume /dev/ttyS7 or /dev/ttyS1.
- F3 Obtain authoritative protocol evidence for frame boundaries, checksum coverage, byte order, and response semantics — **BLOCKED**; supplier documentation or verified captures required; never infer missing rules.
- F4 Implement and test read-only serial receive/capture using only the verified configuration — **BLOCKED** on F1–F3; no serial writes.
- F5 Validate the independent TS58 driver and diagnostic path — **IN PROGRESS**; PRs #2/#3; reconcile branch/base and exact-head test evidence.
- F6 Specify and test acknowledgement, timeout, lost-response, and duplicate-command recovery — **BLOCKED** until authoritative protocol semantics are available.
- F7 Preserve fail-closed hardware dispatch and release interlocks — **IN PROGRESS**; keep all hardware writes and release actions disabled.
- F8 Conduct supervised physical dispense/return acceptance — **BLOCKED / NO-GO**; only after every prerequisite in the physical-testing gate passes and the owner explicitly approves.

### EPIC G — Staging, deployment, and first-location launch
- G1 Select one canonical staging API, database, and environment-variable contract — **BLOCKED**; Issue #23 and PRs #87/#94/#99/#103 expose split-service/configuration risk.
- G2 Prove one coherent staging deployment contains station identity, Terminal secrets, webhook configuration, and matching database migrations — **BLOCKED**; no coherent deployment is currently verified.
- G3 Provision and validate a station-bound credential for the actual TS58 — **BLOCKED**; requires approved staging service and owner-controlled credential provisioning.
- G4 Complete a controlled Stripe test-mode reader transaction — **BLOCKED** on G1–G3; test mode only, no live charge.
- G5 Verify the complete quote → rental → payment → webhook → durable rental state → dashboard path — **NOT STARTED** as an accepted end-to-end test; depends on Epics A–D and G1–G4.
- G6 Build, sign, verify provenance, and install the release APK under a managed TS58 kiosk profile — **IN PROGRESS**; PR #17 and APK provenance work #102; no production deployment yet.
- G7 Install host backup scheduling and failure alerts, then complete a restore rehearsal — **BLOCKED**; Issue #51 and Epic E6.
- G8 Complete first-location operations, support, inventory, and launch rehearsal — **IN PROGRESS**; runbooks PRs #14/#28 exist; actual operational rehearsal and acceptance evidence remain.

### Execution order and rules
1. Finish the active customer checkout test chain A1–A2 first; do not start a duplicate Android checkout implementation.
2. Reconcile and merge verified open PRs in dependency order, beginning with their required base PRs; passing CI alone does not mean merged or complete.
3. Resolve the coherent staging configuration and station credential before attempting the test-mode payment chain B3–B6 and G1–G5.
4. Advance dashboard and business acceptance in parallel only where dependencies permit.
5. Hardware work remains read-only and evidence-led. Physical battery testing remains NO-GO until F1–F7 and the separate owner approval are satisfied.
6. For every small task, record owner, status, evidence, exact-head tests, dependencies, physical-test requirement, files, and PR/commit. Do not change the official overall percentage unless the weighted evidence model supports it.

**Board baseline:** 7 major work packages; 56 small deliverables. Initial statuses are evidence-based snapshots from revision 064, not claims that every task is assigned to a separate worker. The owner and ChatGPT are the active coordination pair unless a GitHub PR explicitly records another owner.

## Session record — seven-epic task breakdown (revision 065)

- **Task:** Convert the JUICED project into seven major work packages and 54 individually trackable deliverables.
- **Responsible area:** Project coordination / cross-workstream execution.
- **Status:** Breakdown recorded in the canonical status file; task statuses are initial evidence-based snapshots.
- **Completion evidence:** Refreshed revision 064 and reviewed the weighted area model, active workstream table, current open PRs/issues, and exact-head CI evidence recorded in the canonical file. Mapped existing PRs/issues into seven epics: Android/customer kiosk, rental/payments, backend/API/database, dashboard/business operations, security/privacy/QA, TS58 hardware/serial, and staging/deployment/launch.
- **Tests performed:** Repository/status/PR/issue inventory review only; no runtime code changed.
- **Test results:** No software test required for this planning artifact. Existing exact-head test results remain individually labelled in the task board; open PRs are not marked complete.
- **Remaining dependencies:** Keep task statuses synchronized with exact-head CI, PR merge state, staging evidence, supplier authorization, and physical acceptance gates.
- **Physical testing required:** No for this breakdown. Physical battery testing remains NO-GO.
- **Files changed:** JUICED_PROJECT_STATUS.md.
- **Git commit / PR:** Canonical update on main; record returned commit SHA after GitHub confirms it.
- **Progress impact:** No weighted area or overall percentage change. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — PR #82 self-reported inventory operator attribution (revision 067)

- **Task:** Resolve the inventory reconciliation audit-attribution ambiguity without implying that a caller-supplied operator reference is an authenticated identity.
- **Responsible area:** Backend & API; Dashboard & business features; QA & security.
- **Status:** API, OpenAPI, and regression-test changes committed to existing PR #82 branch; exact-head CI queued.
- **Completion evidence:** Re-fetched canonical status revision 066 before updating. Confirmed PR #82 current branch `inventory/reconciliation-sessions` at original head `00b0bbe1f46ccc60a79580ce05d562671e689a75`. Updated reconciliation POST response and GET history with `actor_ref_source=request_body_self_reported` and `actor_ref_verified=false`; changed audit `actor_type` to `self_reported_operator` and stored the same provenance in audit metadata. OpenAPI now describes the field as self-reported and not an authenticated individual identity. Test asserts the POST response, history record, and audit event all preserve the unverified label.
- **Tests performed:** Read the existing review finding and current handler, OpenAPI schema, and flow-test source; fetched current PR head and workflow runs `52220013586` and `52220011666`.
- **Test results:** Exact-head workflow `52220013586` and duplicate event run `52220011666` are queued on `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; no pass claimed. Previous PR #82 workflow `52199110000` passed before these changes and does not validate the new assertions.
- **Remaining dependencies:** Await exact-head CI and inspect all steps. This change makes attribution explicitly self-reported; individual operator identity still requires a future authenticated per-user principal rather than the shared admin bearer token. PR #82 remains open/draft and physical inventory count still requires an operator's real stock check.
- **Physical testing required:** Yes for actual inventory reconciliation; this code/test change itself requires no physical testing. No device commands or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/app.py`, `backend/openapi.yaml`, and `backend/tests/test_flow.py` on PR #82 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** API `3e521b21465df1660aaeb21ab83117b83a545973`; OpenAPI `a80292823ab07ac576d972c6c9e00949dc63427e`; test/current head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; PR #82; CI `52220013586` / `52220011666`; comment ID `8138395005`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and PR review. Official overall remains 60.1%.


## Session record — PR #82 self-reported actor attribution exact-head CI passed (revision 068)

- **Task:** Verify the inventory reconciliation self-reported actor attribution change on the exact PR head.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Completed code/test change and exact-head CI verification; PR remains open/draft.
- **Completion evidence:** Re-fetched canonical revision 067 before update. PR #82 exact current head is `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`. API response and history label `actor_ref_source=request_body_self_reported` and `actor_ref_verified=false`; audit event type is `self_reported_operator` and audit metadata records the same provenance. OpenAPI descriptions and regression assertions cover all three surfaces.
- **Tests performed:** Fetched exact workflow `52220013586` and all job/step conclusions; inspected exact current PR head.
- **Test results:** Backend workflow `52220013586` completed SUCCESS on exact head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; all steps passed, including backend regression tests. Duplicate workflow `52220011666` was triggered on the same head; no separate result is needed to establish the successful run.
- **Remaining dependencies:** PR #82 remains open/draft and requires review/merge. Individual authenticated operator identity is still not available through the shared admin bearer; the implementation deliberately labels the submitted reference as self-reported rather than verified. Actual stock count still requires physical operator reconciliation.
- **Physical testing required:** Yes for actual inventory reconciliation; no for this API/test change. No hardware command, serial access, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/app.py`, `backend/openapi.yaml`, and `backend/tests/test_flow.py` on PR #82 branch; `JUICED_PROJECT_STATUS.md` on `main`.
- **Git commit / PR:** API `3e521b21465df1660aaeb21ab83117b83a545973`; OpenAPI `a80292823ab07ac576d972c6c9e00949dc63427e`; test/current head `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; PR #82; workflow `52220013586`; comment ID `8138402441`.
- **Progress impact:** No weighted area or overall completion increase. This resolves the attribution-label ambiguity in code and tests, but the PR is unmerged and does not establish authenticated individual identity. Official overall remains 60.1%.


## Session record — PR #121 duplicate backup-fix coordination audit (revision 069)

- **Task:** Reconcile newly visible PR #121 against the already updated SQLite backup/restore work in PR #64 to prevent duplicate implementation or conflicting merge order.
- **Responsible area:** Backend & API; operations & recovery; project coordination.
- **Status:** Duplicate scope identified and documented; no branch or PR closed.
- **Completion evidence:** Re-fetched canonical revision 068 and inspected PR #121 metadata, commit list, changed-file patch, and source. PR #121 branch `fix/sqlite-restore-atomic-no-clobber` is based on `ops/sqlite-backup-restore-v2` at base SHA `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; its only changes repeat atomic `os.link` publication and the concurrent-target test. PR #64 now contains those changes plus restore-copy failure cleanup and scheduler/alert prerequisite documentation, with exact-head CI success on `16075c0e322b3410d14252642b8b0fb39e928234`.
- **Tests performed:** Read-only comparison of PR #121 diff and PR #64 exact-head source/workflow evidence.
- **Test results:** No new test run; this was a coordination audit. PR #64 exact-head workflow `52219480247` previously passed. PR #121's duplicate change is not treated as additional project progress.
- **Remaining dependencies:** Project owner/maintainer should reconcile PR #121 with PR #64 and close or repurpose the duplicate only after reviewing its branch. Do not merge both copies. Issue #51 still requires selected-host timer configuration, a successful scheduled backup, tested alert delivery, and restore rehearsal.
- **Physical testing required:** No for this coordination review. No production restore, payment, hardware, serial, or battery operation. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` on `main` only.
- **Git commit / PR:** PR #121 coordination comment `8138411904`; duplicate PR #121; canonical status update on `main`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%.


## Session record — API/OpenAPI and dashboard security exact-head verification (revision 070)

- **Task IDs:** C1 (route/auth/OpenAPI conformance) verified in open PR; C2 (full field-level and observed-runtime conformance) remains in progress; D1 (safe DOM rendering and CSV formula neutralization) verified in open PR; E8 (browser-level hostile-payload/XSS and CSP validation) remains not started.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Review and exact-head verification completed. No runtime code changes made in this session; PR #122 review finding acknowledged and documented.
- **Completion evidence:** Re-fetched canonical status revision 069 before update. PR #122 head `c7727e1451753aef20024021e80e76aded0b3947` is based on main; current exact-head workflow `52219682416` succeeded. Its tests now explicitly cover required templated path parameters, three-digit response statuses, customer rental `Idempotency-Key` plus 200/201/409 retry statuses, payment/return 501/409 placeholders, admin/public security declarations, route parity, and representative request/response schemas. The earlier review finding `8138287916` is therefore addressed on current head; follow-up comment `8138455981` records the evidence. PR #84 head `be1969bd3bec7088493ad69c2ddb4b4ee264806b` retains DOM-safe rendering, URL-encoded dynamic identifiers, and CSV formula neutralization. Its exact-head workflow `52219822040` succeeded, with all seven static regression tests passing. Runtime admin authorization in main's handler checks a configured bearer token using constant-time comparison and otherwise permits only loopback-to-loopback development access.
- **Tests performed:** Fetched complete PR #122 OpenAPI YAML and test source, dashboard source and focused tests, main FastAPI/legacy handler authorization gate, PR metadata, parent PR #42, exact-head Actions runs and all job steps.
- **Test results:** PR #122 workflow `52219682416`: success; backend regression and OpenAPI contract test step passed on exact head `c7727e1451753aef20024021e80e76aded0b3947`. PR #84 workflow `52219822040`: success; dashboard safe-rendering regression step passed on exact head `be1969bd3bec7088493ad69c2ddb4b4ee264806b`. Static dashboard tests do not establish browser execution/XSS resistance or CSP behavior.
- **Remaining dependencies:** PR #84 is stacked on parent PR #42 (`dashboard/remove-dynamic-inline-handlers`), which remains open/draft; do not merge #84 ahead of #42. Browser-level hostile-payload and CSP validation (E8) remains outstanding because the current focused workflow runs static Python assertions only. Issue #55/C2 still requires broader field-level schemas and observed runtime response conformance beyond the covered representative routes. Both PRs remain open/draft and require final review/merge readiness.
- **Physical testing required:** No. Software/static CI only. No hardware writes, battery release, live Stripe charge, or production deployment.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this session. No runtime PR files changed.
- **Git commit / PR:** PR #122 head `c7727e1451753aef20024021e80e76aded0b3947`, workflow `52219682416`, review follow-up comment `8138455981`; PR #84 head `be1969bd3bec7088493ad69c2ddb4b4ee264806b`, workflow `52219822040`; parent PR #42 head `3d476e67cb66ed6d0bc78ec21c111bd6ce4da9f0`. Status commit pending GitHub confirmation.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; open PRs and static-only security tests do not constitute merged or browser-verified completion.


## Session record — Android customer checkout assignment refresh (revision 071)

- **Task IDs:** A1 (customer rental catalog and checkout instrumentation); A2 (selected rental price in confirmation).
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Existing PR chain reviewed; focused fixes are present in PR #124; exact-head Android CI remains in progress. No merge performed.
- **Completion evidence:** Fetched the latest canonical status before work (revision 70) and refreshed PRs #119 and #124. PR #119 head is `0bd21321f0d5825c6b564727c7d81ba5efccdbb6`, based on `integration/pricing-webhook-safe` at `50af3b84bda224a9f2a83f879bf35660206f8e05`; its exact-head workflow `52218635852` failed because `MockWebServer.url()` performed hostname resolution inside `ActivityScenario.onActivity`. PR #124 is stacked directly on PR #119 at that exact base SHA and its current head is `34357dc3fa31ad9859a6d073427ec77de6bcc74e`. The follow-up moves URL resolution to the instrumentation thread and corrects the selected two-hour plan response to 900 minor units, asserting that the actual `Rental confirmed:` status contains `9.00`.
- **Tests performed:** Fetched exact-head workflow summaries and job steps for PRs #119/#124; inspected PR #124 patch; confirmed its APK/TS58 ABI build and protocol unit test steps passed. Its Android emulator smoke test is still in progress; report upload has not started. Reviewed Issue #62 acceptance criteria.
- **Test results:** PR #119 run `52218635852`: FAILED on exact head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` (26/32 instrumentation tests passed; six shared setup failures). PR #124 run `52219886763`: IN PROGRESS on exact head `34357dc3fa31ad9859a6d073427ec77de6bcc74e`; build, ABI and protocol steps passed, emulator instrumentation pending. No current-head Android pass claimed.
- **Dependency/overlap review:** PR #124 correctly depends on PR #119 and must not merge first. PR #77 is a parallel older customer checkout coverage branch against the same integration base; it changes `MainActivity.kt` and adds a separate `CustomerRentalCheckoutRecoveryTest`, with a successful historical exact-head workflow `52200921964` on `586affacf8b52fd2d198f0cbe7ebc905ad170f78`. PR #77 is not the base of #119/#124; its overlapping coverage and MainActivity changes must be reconciled by the maintainer before merge to avoid duplicate/conflicting customer checkout tests. PR #85 also targets the integration branch and remains a separate kiosk-shell dependency. No assignees are visible on #119/#124; private ChatGPT work ownership cannot be inspected.
- **Remaining dependencies:** Await run `52219886763` completion and inspect the full instrumentation result/report. If green, review PR #119/#124 together with PR #77 and PR #85 on the current integration base; merge only after the maintainer resolves overlap and confirms the required base/dependency order. Keep Issue #62 open until accepted/integrated. Do not count the older PR #77 run as evidence for the current PR #119/#124 heads.
- **Physical testing required:** No for disposable local HTTPS instrumentation. No live Stripe, production deployment, real station credential, UART, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this status update; Android test source remains on PR #124 branch.
- **Git commit / PR:** Existing PRs #119 and #124; exact-head runs `52218635852` and `52219886763`; canonical status commit recorded after GitHub confirms the update.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; PR #124 is open and exact-head CI is unfinished.


## Session record — PR #122 admin request/response schema expansion (revision 072)

- **Task IDs:** C2 — field-level request/response schemas and error-status contract coverage (partial implementation; exact-head CI pending). C1 remains verified on the earlier PR head.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Three verified admin endpoint contracts expanded on existing PR #122 branch; exact-head CI running.
- **Completion evidence:** Re-fetched canonical revision 071 before updating. Compared `backend/openapi.yaml` on the PR branch with the active legacy handler in `backend/app.py` on main. Confirmed the location-create handler requires a 1–120 character name, accepts a 1–80 character timezone defaulting to America/Chicago, returns location_id/name/timezone/status, and returns 400/409 errors. Confirmed machine registration requires a 1–40 character code restricted to letters/numbers/hyphens/underscores and a display name up to 120 characters, optionally accepts location_id, returns machine_id/public_code/display_name/location_id/offline/disabled/hardware_control_enabled=false, and returns 400/404/409. Confirmed pricing upsert requires machine_code, positive integer duration, nonnegative integer minor amount, accepts three-letter currency default USD and active default true, returns the persisted pricing rule, and returns 400/404.
- **Tests performed:** Added OpenAPI request and response component schemas, required requestBody references, response schema references, and documented error responses. Added contract assertions for required fields, maximum lengths, response references, and status coverage. Fetched exact current PR head and workflow/job details.
- **Test results:** Exact-head workflow `52220500253` is in progress on `6598a30c86e302ea6d0e73f73d904858602f3390`; dependency install is in progress and the backend regression/OpenAPI contract test step has not started. No pass claimed.
- **Remaining dependencies:** Await exact-head CI. Extend field-level schemas to other admin routes and verify runtime response bodies/observed statuses where appropriate. PR #122 remains open/draft and Issue #55 remains open. PR #84 browser-level hostile-payload/CSP gap remains open; PR #84 is stacked on parent PR #42, which remains open/draft.
- **Physical testing required:** No. Documentation and backend contract tests only; no hardware writes, battery release, payment, or production deployment.
- **Files changed:** `backend/openapi.yaml` and `backend/tests/test_openapi_contract.py` on PR #122 branch; `JUICED_PROJECT_STATUS.md` on main.
- **Git commit / PR:** OpenAPI commit `b6ad1d8309de65eb6dde6437c9ff3b303241e8b9`; test/current head `6598a30c86e302ea6d0e73f73d904858602f3390`; PR #122. Workflow `52220500253`. PR comment `8138475692`.
- **Progress impact:** No weighted area or overall completion increase pending exact-head CI and broader C2 acceptance. Official overall remains 60.1%.


## Session record — PR #122 OpenAPI YAML repair after exact-head CI failure (revision 073)

- **Task ID:** C2 — field-level request/response schemas and error-status contract coverage.
- **Responsible area:** Backend & API; QA & security.
- **Status:** Initial schema expansion CI failed due to malformed YAML; root cause corrected; repaired exact-head CI pending.
- **Completion evidence:** Exact-head run `52220500253` on `6598a30c86e302ea6d0e73f73d904858602f3390` failed at OpenAPI YAML parsing before contract test class setup. The log identified a truncated `MachineRegisterRequest.public_code` flow mapping at line 149. Root cause was the JavaScript string replacement token `$'` in a replacement string, which expanded to the original suffix and truncated the inserted YAML. Reconstructed the complete OpenAPI file from the prior known-good PR #122 blob `f867db82e4c049702eff981cfc761e2bd076d6ba`, reapplied the three request/response contract blocks using callback-based replacements (so replacement tokens are not expanded), and verified the fetched file is 26,903 characters and retains the full `paths:` section and the newly added schemas.
- **Tests performed:** Retrieved the complete GitHub Actions job log for run `52220500253`; inspected the exact parser exception; fetched and compared the prior known-good OpenAPI file; re-fetched the repaired branch file and PR head.
- **Test results:** Run `52220500253` failed at YAML parsing (54 backend tests ran; OpenAPI contract test class setup errored). Repair commit `6d575af429fb870c56cafbe820a4696cfe2e28cf` is now the exact PR head. Workflow `52220635616` is in progress; Python setup is running and contract tests have not started. No pass claimed.
- **Remaining dependencies:** Await exact-head run `52220635616`; if it fails, inspect its full job log and fix only the reported defect. C2 remains incomplete across other admin routes. PR #122 remains open/draft; Issue #55 remains open.
- **Physical testing required:** No. OpenAPI documentation and backend tests only; no hardware writes, battery release, payment, or production deployment.
- **Files changed:** `backend/openapi.yaml` on PR #122 branch (reconstructed from known-good content plus schema additions); canonical status file on main.
- **Git commit / PR:** Repair commit/current PR head `6d575af429fb870c56cafbe820a4696cfe2e28cf`; PR #122; failed workflow `52220500253`; repaired exact-head workflow `52220635616`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%.


## Session record — PR #122 admin contract schema exact-head CI passed (revision 074)

- **Task ID:** C2 — field-level request/response schemas and error-status contract coverage (three admin endpoints completed; broader route coverage remains in progress).
- **Responsible area:** Backend & API; QA & security.
- **Status:** Three verified admin endpoint contracts expanded on existing PR #122 branch; repaired exact-head CI passed.
- **Completion evidence:** Re-fetched canonical revision 073 before updating. PR #122 current head is `6d575af429fb870c56cafbe820a4696cfe2e28cf`. Compared request validation and returned JSON in main's `backend/app.py` against OpenAPI. Added schemas and required request bodies for location creation, machine registration, and pricing upsert; response schemas and observed 400/404/409 statuses are documented where the handler returns them. Added tests for required fields, length bounds, response references, and error status coverage.
- **Tests performed:** Inspected full workflow `52220635616` and decoded job log `161485490926`; verified PR head and OpenAPI/test file blobs after repair.
- **Test results:** Exact-head workflow `52220635616` succeeded on `6d575af429fb870c56cafbe820a4696cfe2e28cf`. Full backend regression/OpenAPI contract suite ran 63 tests and reported `OK`; new `test_admin_create_and_update_requests_match_handler_contracts` passed. Earlier failed run `52220500253` on the preceding head is superseded; it failed during YAML parsing before the contract class ran.
- **Remaining dependencies:** C2 remains in progress for other admin routes and broader observed-runtime conformance. PR #122 remains open/draft and Issue #55 remains open. PR #84 static security checks pass, but browser-level hostile-payload/CSP validation (E8) remains outstanding. PR #84 is stacked on open/draft parent PR #42; do not merge out of dependency order.
- **Physical testing required:** No. Backend tests and OpenAPI contract documentation only. No hardware writes, battery release, payments, or production deployment.
- **Files changed:** `backend/openapi.yaml` and `backend/tests/test_openapi_contract.py` on PR #122 branch; canonical status file on main.
- **Git commit / PR:** OpenAPI repair and schema commit/current head `6d575af429fb870c56cafbe820a4696cfe2e28cf`; test commit `6598a30c86e302ea6d0e73f73d904858602f3390`; PR #122; workflow `52220635616`; job `161485490926`; PR comment `8138504540`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; this is an open PR and does not yet constitute merged-main completion.


## Session record — PR #84 browser security coverage documentation and CSP boundary (revision 075)

- **Task IDs:** D1 — safe DOM rendering and CSV formula neutralization verified in open PR; E8 — browser hostile-payload/XSS tests now present and passed on code head, CSP validation remains incomplete.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Reviewed and documented the browser-test coverage and separate CSP limitation; documentation/workflow update committed; exact current-head CI pending.
- **Completion evidence:** Re-fetched canonical revision 074 before update. PR #84 had advanced to code head `83f94ccc931415eddf59c6b4009960e15972f30a`; reviewed `backend/tests/test_dashboard_browser_security.py`, workflow, and updated changed-file list. Chromium/Playwright tests intercept hostile API values (img/svg event payloads), assert no injected DOM nodes or execution sentinel, exercise encoded location identifier dispatch, and verify CSV formula neutralization. Both exact-code-head workflow runs `52220619175` and `52220616653` passed; both installed Chromium and ran the browser security test step. Reviewed the dashboard-serving route: it sets content type, content length and no-store, but no CSP header was observed. The existing documentation incorrectly said browser testing awaited a harness; updated it to describe the now-present Playwright tests and explicitly state CSP remains a separate task.
- **Tests performed:** Inspected current PR #84 browser test, static test, workflow and docs; fetched all steps for runs `52220619175` and `52220616653`; re-fetched current PR head and docs after edits.
- **Test results:** Runs `52220619175` and `52220616653` passed on code head `83f94ccc931415eddf59c6b4009960e15972f30a`. Docs and workflow trigger updated in commits `e83c5505db42165cc07cbe020c7825a1d7654db3` and `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`; exact new-head workflow `52220768397` remains in progress at Chromium dependency installation. No pass claimed for the newest head yet.
- **Remaining dependencies:** Await workflow `52220768397` on exact head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`. CSP still needs a deliberate policy compatible with inline scripts/handlers or their removal, plus browser/header validation. PR #84 remains stacked on open/draft PR #42; preserve dependency order.
- **Physical testing required:** No. Browser automation only; no physical hardware, payments, or production deployment.
- **Files changed:** `docs/DASHBOARD_SAFE_RENDERING.md` and `.github/workflows/dashboard-safe-rendering.yml` on PR #84 branch; canonical status file on main.
- **Git commit / PR:** Workflow commit `e83c5505db42165cc07cbe020c7825a1d7654db3`; docs/current PR head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`; PR #84; prior code-head runs `52220619175` / `52220616653`; newest-head run `52220768397`.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; PR remains open/draft and CSP remains unverified.

## Session record — API and dashboard security integration exact-head verification (revision 076)

- **Task IDs:** C1 — route/auth/OpenAPI contract enforcement verified in open PR; C2 — field-level schema coverage partially verified, broader route and observed-runtime conformance remains in progress; D1 — safe DOM rendering and CSV formula neutralization verified in open PR; E8 — browser-level hostile-payload/XSS checks verified in open PR, CSP validation remains in progress.
- **Responsible area:** Backend & API; Dashboard & business features; QA & security.
- **Status:** Review and exact-head verification completed for PRs #122 and #84. Browser tests and CI were added to the existing PR #84 branch. No merge performed.
- **Completion evidence:** Re-fetched canonical revision 075 before this update. PR #122 current head `6d575af429fb870c56cafbe820a4696cfe2e28cf` passed exact-head workflow `52220635616`; the complete backend regression/OpenAPI suite ran 63 tests successfully. C1 route inventory, AdminBearer/public-route declarations, path parameters, status-code format, Idempotency-Key/retry behavior, and payment/return placeholder assertions are present. C2 additionally documents and asserts request/response contracts for location creation, machine registration, and pricing upsert; Issue #55 remains open for other endpoints and broader observed-runtime conformance.
- **Dashboard/security review:** PR #84 is stacked on parent PR #42; PR #42 remains open/draft and is the required base dependency. The earlier `toggleLocation(id)` path-encoding finding is addressed in the current PR #84 source and covered by a focused static assertion. The dashboard contains no reviewed `.innerHTML`, `.outerHTML`, `.insertAdjacentHTML`, `document.write`, `eval`, or `new Function` sinks. CSV venue names are formula-neutralized. Added Playwright/Chromium tests that intercept hostile API values across location, machine, rental, bank, audit, customer, campaign, maintenance, and support views; assert hostile markup remains text and does not execute; exercise slash-containing location ID action encoding; and run the actual CSV export against a formula-like venue name.
- **Tests performed:** Inspected current PR #84 and #122 diffs, workflow definitions, PR dependency metadata, and relevant review comments. Checked exact-head workflows and all job steps/log summaries. Reviewed PR #58 CSP proposal and current main handler behavior; main does not yet provide the proposed CSP header.
- **Test results:** PR #122 workflow `52220635616` succeeded on exact head `6d575af429fb870c56cafbe820a4696cfe2e28cf`; 63 backend regression/OpenAPI tests passed. PR #84 workflow `52220768397` succeeded on exact head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`; seven static dashboard tests and three Playwright/Chromium browser tests passed. Earlier browser workflow attempt on Ubuntu 26.04 failed because Playwright 1.55 does not support that runner; workflow was pinned to Ubuntu 24.04 and the exact-head rerun passed.
- **Dependencies and remaining work:** Do not merge PR #84 before PR #42. PR #42 has no standalone workflow evidence; PR #84's exact-head suite validates the stacked branch content, but the parent/child merge sequence still needs maintainer review. PR #58 remains open/draft and proposes report-only CSP; it has no verified exact-head CI in this review. CSP must be integrated and tested on the intended staging origin, with inline script/style violations reviewed before any enforcement. C2 remains open for field-level schemas and observed statuses on the rest of the API route set.
- **Physical testing required:** No. Source review, backend tests, and browser automation only. No credentials exposed, no payments, no serial access/writes, no hardware dispatch, no battery release, and no production deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_dashboard_browser_security.py` and `.github/workflows/dashboard-safe-rendering.yml` on PR #84 branch; documentation in `docs/DASHBOARD_SAFE_RENDERING.md` on the same branch; this canonical status file on main. No dashboard runtime code changed in this session.
- **Git commit / PR:** PR #122 head `6d575af429fb870c56cafbe820a4696cfe2e28cf`, workflow `52220635616`. PR #84 head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`, workflow `52220768397`, job `161485930763`, PR comment `8138511270` and exact-head follow-up `8138536512`. Parent PR #42 head `3d476e67cb66ed6d0bc78ec21c111bd6ce4da9f0`; CSP proposal PR #58 head `cc52ea88a3d81e71943b28b39a3fdcc9bd0dc6f8`.
- **Progress impact:** No weighted area or overall completion increase. PRs remain open/draft; C2 is partial and CSP remains unverified. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — exact-head CI refresh across five active workstreams (revision 077)

- **Task:** Reconcile current exact-head CI for the active Android checkout, encrypted credential storage, rental idempotency/migration preflight, OpenAPI contract, and dashboard security workstreams.
- **Responsible area:** Cross-workstream verification / project coordination.
- **Status:** Exact-head CI refresh completed. All five queried PR heads have successful associated workflow runs. All PRs remain open; no merge or runtime changes performed.
- **Completion evidence:** Re-fetched the canonical status file at revision 76 before updating. Refreshed PR metadata and exact current heads: PR #124 `34357dc3fa31ad9859a6d073427ec77de6bcc74e`; PR #116 `5760c8175444507976139f2009b4c79506f13b36`; PR #117 `2f1f001bef5729dad4d9b6926f87d0e089912a13`; PR #122 `6d575af429fb870c56cafbe820a4696cfe2e28cf`; PR #84 `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1`. Queried workflow runs by each exact commit SHA and confirmed the associated run completed successfully.
- **Tests performed:** Fetched workflow jobs for each associated run and confirmed the single required job concluded successfully: Android kiosk build #124 run `52219886763`; Android kiosk build #116 run `52218021039`; backend tests #117 run `52219036347`; backend contract/regression #122 run `52220635616`; dashboard safe-rendering #84 run `52220770142`.
- **Test results:** All five workflow runs completed with conclusion SUCCESS. This confirms CI on the listed heads only; it does not establish merge, deployment, physical station acceptance, live payment, or battery dispensing. PR #124 remains stacked on PR #119; dependency/overlap review is still required. PR #84 remains stacked on PR #42; preserve dependency order. CSP validation remains separate.
- **Remaining dependencies:** Review each PR's changed files and dependencies, resolve stacked/overlapping branches, and merge only after maintainer review. Keep physical battery testing NO-GO and all live payment/production/hardware actions disabled until their independent gates pass.
- **Physical testing required:** No. Read-only GitHub metadata and CI status inspection only.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update on `main`; commit SHA to be verified after write.
- **Progress impact:** No weighted area or overall completion increase. The five workflows validate open PR heads and do not constitute merged-main or full acceptance. Official overall remains 60.1%.

## Session record — C2 customer, campaign, and inventory contract expansion (revision 078)

- **Task ID:** C2 — field-level request/response schemas and observed-status contract coverage; six representative customer/admin create-update routes now have focused schema assertions, broader route coverage remains in progress.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Additional OpenAPI schemas and regression assertions committed to existing draft PR #122 branch; exact-head CI passed.
- **Completion evidence:** Re-fetched canonical revision 077 before update. Confirmed PR #122 remained open/draft, unassigned, and at head `6d575af429fb870c56cafbe820a4696cfe2e28cf` before edits. Compared the active handler branches in `backend/app.py` with the OpenAPI contract. Added customer-create request/response schemas with the handler's customer_ref/name/email/phone limits and 201/400/409 behavior. Added campaign-create request/response schemas for name, supported creative types, HTTPS or uploaded creative URLs, target URLs, duration bounds, optional scheduling strings, up to 500 machine targets, allowed statuses, and 201/400/404 behavior. Added inventory-status request/response schemas for the allowed inventory states and the invariant `hardware_control_enabled: false`; documented 200/400/404 outcomes. Avoided asserting ISO date-time validation for campaign timestamps because the handler currently treats them as strings and compares them lexically rather than parsing them.
- **Tests performed:** Added `test_customer_campaign_and_inventory_admin_contracts_match_handler` to `backend/tests/test_openapi_contract.py`, checking requestBody refs, required fields, length limits, enums, bounds, response refs, error statuses, and hardware-disabled invariant. Ran exact-head backend workflow `52221091648` and inspected its job and log summary.
- **Test results:** Workflow `52221091648` completed SUCCESS on exact PR #122 head `acbde03f0bad28cb9ada2a3682d21de09b7e7105`; all 64 backend regression/OpenAPI contract tests passed. New customer/campaign/inventory contract test passed. PR #122 remains open/draft; this is verified in an open PR, not merged-main completion.
- **Remaining dependencies:** Continue C2 across other route schemas and observed-runtime status conformance, especially location update, machine assignment, bank assignment, ad-events, maintenance/support, reports, customer history, and remaining payment/admin routes. Issue #55 remains open. Preserve existing PR dependencies and avoid duplicating route implementations owned by other PRs.
- **Physical testing required:** No. OpenAPI documentation and automated backend tests only. No credentials exposed, no payment, no serial access/writes, no hardware dispatch, no battery release, and no production deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/openapi.yaml` and `backend/tests/test_openapi_contract.py` on PR #122 branch; this canonical status file on main.
- **Git commit / PR:** OpenAPI commits `0b3eae1dbfbc7d8e4adb48574641534166b63172` and `5d7b239a02b771d99e046ce7f079970253548ca7`; test commit/current head `acbde03f0bad28cb9ada2a3682d21de09b7e7105`; PR #122; workflow `52221091648`; job `161486935955`; Issue #55 progress comment `8138574097`.
- **Progress impact:** No weighted area or overall completion increase. C2 remains partial and PR #122 remains open/draft. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — inventory reconciliation workstream 8 overlap and acceptance audit (revision 079)

- **Task:** Execute Workstream 8 (inventory reconciliation) without duplicating existing repository work; reconcile issue #34, PR #52, and the existing reconciliation implementation in PR #82.
- **Responsible area:** Dashboard / business features; inventory auditability and reconciliation.
- **Status:** Audit completed. No new implementation branch or duplicate PR created because the requested reconciliation-session slice is already implemented in open PR #82.
- **Completion evidence:** Refreshed canonical status before work (revision 078, official weighted estimate 60.1%). Issue #34 remains open and defines the broader inventory workflow. PR #52 is a draft first slice covering reasoned/operator-labelled manual status changes and slot assignment, with append-only audit metadata; its own scope explicitly excludes reconciliation sessions, physical-count discrepancy resolution, receiving/removal workflows, and exports. PR #82 is an open draft directly implementing admin-authenticated reconciliation create/list endpoints, expected-inventory snapshots, operator-entered observations, missing/unexpected/duplicate discrepancy reporting, and non-mutating audit records. PR #82 changed files are `.github/workflows/inventory-reconciliation-tests.yml`, `backend/app.py`, `backend/openapi.yaml`, and `backend/tests/test_flow.py`. Its exact current head is `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`.
- **Audit-attribution finding:** The shared admin bearer does not identify an individual. PR #82 now explicitly labels the request-body operator reference as self-reported (`actor_ref_source=request_body_self_reported`, `actor_ref_verified=false`) in response, history, and audit metadata; it does not claim verified identity. The existing review thread remains unresolved in GitHub despite the author reporting the correction. A future per-user principal is still needed for verified individual attribution.
- **Tests performed:** Refreshed issue #34, PR #52, PR #82, PR #82 comments/reviews/review threads, changed-file lists, and exact-head Actions runs. Queried PR #52's exact head for pull-request workflow runs.
- **Test results:** PR #82 exact-head workflow run `52220013586` completed successfully on `9d7376cabb7d299c4ed9d1597d3497429fd2deb2`; the `backend-tests` job and every reported step, including `Run backend regression tests`, succeeded. No pull-request workflow run was returned for PR #52 head `3bee72739505a1420d0683db50d6e1ff3bfa8bd8`; no CI pass is claimed for PR #52.
- **Remaining issue #34 scope:** PR #52 and PR #82 are draft/open and unmerged. Their combined scope does not yet demonstrate the full owner-facing inventory workflow, including receiving/removal flows, filters/exports for unresolved discrepancies and history, duplicate serial and station/location/slot validation across all mutation paths, concurrent adjustment coverage, and end-to-end reconciliation totals. These are candidate follow-up gaps only; inspect current main and branch diffs again after the two existing PRs are reconciled before implementation. Do not duplicate either branch.
- **Dependencies:** Review and merge ordering for PR #52 and PR #82 must be coordinated because both modify `backend/app.py`; PR #52 also changes `backend/dashboard.html`. Confirm compatibility against the latest main and each other's heads before merging. No merge performed.
- **Physical testing required:** No. Reconciliation is observational and uses operator-entered synthetic records. Physical battery testing remains NO-GO; no hardware commands or inventory mutation were performed.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Commit / PR:** Canonical status update on `main`; verify commit SHA and resulting content after write.


## Session record — inventory reconciliation workstream 8 acceptance review (revision 80)

- **Task:** Continue Workstream 8 for Issue #34; review existing PR #52 and PR #82, avoid duplicate implementation, and identify remaining acceptance gaps.
- **Responsible area:** Backend/API; dashboard/business inventory; QA/security.
- **Status:** Existing implementation reviewed; evidence-backed blockers posted to both active PRs. No competing branch or duplicate implementation created.
- **Completion evidence:** Refreshed canonical status revision 078, Issue #34, all open PRs/issues, branch inventory, PR #52 and PR #82. Issue #34 remains open. PR #52 is draft/open at 3bee72739505a1420d0683db50d6e1ff3bfa8bd8 and adds reasoned manual status/slot adjustments with audit events. Its current power_banks schema has no database-level unique constraint/index for non-null (machine_id, slot_number); assignment checks occupancy with a SELECT before UPDATE, and no concurrency test is present. PR #82 is draft/open at 9d7376cabb7d299c4ed9d1597d3497429fd2deb2; it creates/listens reconciliation snapshots, classifies missing/unexpected/duplicate operator observations, writes audit history, and explicitly labels actor references as self-reported/unverified. Its exact-head backend workflow 52220013586 passed all job steps. Each reconciliation POST still generates a new UUID and creates a new audit event; no idempotency key or same-key/concurrent retry coverage exists. Expected serials are all records assigned to a machine regardless of inventory status, so the current snapshot is a serial-assignment comparison, not category-aware status reconciliation or verified physical truth.
- **Tests performed:** Read-only review of PR #52 and #82 diffs, source, schema, OpenAPI, regression tests, workflow definition and exact-head run jobs; re-queried workflow runs for both exact PR heads.
- **Test results:** PR #82 exact head 9d7376cabb7d299c4ed9d1597d3497429fd2deb2: workflow 52220013586 completed SUCCESS; backend regression test step passed. PR #52 exact head 3bee72739505a1420d0683db50d6e1ff3bfa8bd8: no workflow runs returned for that SHA; CI is unverified. No local or physical inventory tests were executed.
- **Remaining dependencies:** PR #82: add request idempotency (unique scoped key, payload fingerprint, exact retry returns original snapshot, changed-payload reuse rejected, concurrent duplicate tests); document or implement category-aware status snapshot semantics without promoting operator observations to verified telemetry; keep receiving/removal and discrepancy resolution tracked separately. PR #52: enforce unique non-null (machine_id, slot_number) at database level, handle conflicts as 409, add concurrent assignment and cross-station/invalid-slot tests, and obtain exact-head CI. Both branches touch backend/app.py and backend/openapi.yaml while independently based on main; reconcile/rebase in a deliberate merge order rather than merging overlapping stale branches blindly. Preserve PR #52 manual-adjustment audit work and PR #82 observational-only boundary. Issue #34 remains open until receiving/removal, discrepancy resolution, filters/exports, category totals, and all acceptance tests are addressed.
- **Physical testing required:** Yes for actual physical counts and inventory acceptance. No for this code review. Do not claim stock is physically verified. No hardware commands, serial writes, battery release, live payments, or production deployment. Physical battery testing remains NO-GO.
- **Files changed:** JUICED_PROJECT_STATUS.md only.
- **Git commit / PR:** Review comments 8138610396 on PR #82 and 8138610864 on PR #52; canonical status update on main, revision 80.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; existing open PR code and passing CI do not establish complete inventory reconciliation or physical stock verification.


## Session record — backup/restore missing-file coverage and operational blocker audit (revision 081)

- **Task ID:** Workstream 7 — Database Backup Operations; Issue #51.
- **Responsible area:** Backend operations, database reliability, deployment runbook.
- **Status:** Existing backup/restore implementation audited and extended on PR #64; targeted exact-head CI passed. Operational host deployment remains blocked and Issue #51 stays open.
- **Completion evidence:** Re-read canonical revision 080 before updating. Reviewed Issue #51, PR #64, PR #121, current changed-file lists, branch heads and exact-head Actions. PR #64 remains open/draft, based on `main` at `d1b27b6282a48a8a61529123668ba242dd2b6165`, and its updated head is `c3977dbebc2c103d11869982af772ca96dd4dd1c`. Audited `backend/backup.py`, `backend/tests/test_backup.py`, `backend/app.py`, and `backend/README.md`. Existing code uses SQLite online backup; validates SQLite integrity and foreign keys; writes sidecar metadata with UTC time, size, SHA-256, schema user_version and table count; verifies manifest and copied restore; restricts retention to valid generated artifacts; refuses existing restore targets and uses atomic create-if-absent publication; and validates persistent storage on production-like startup (including Render detection). The test fixture proves synthetic rental, payment-reference, inventory, and audit rows survive restore. PR #121 remains open/draft, stacked on the older PR #64 head `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3`; its no-clobber change is already present and tested in PR #64. No PR #121 workflow was returned for its exact head in either pull_request or push event.
- **Changes made:** Added two tests to the existing PR #64 branch only: `test_backup_rejects_missing_source_database_without_creating_artifacts` and `test_restore_rejects_missing_backup_file_without_publishing_target`. This closes the explicit missing-file coverage gap without creating another PR or duplicating PR #121.
- **Tests performed:** Queried PR #64 exact-head workflows and inspected job `161487802864` and its complete log. Workflow `52221358356` passed on exact head `c3977dbebc2c103d11869982af772ca96dd4dd1c`; all 15 tests in `python -m unittest backend.tests.test_backup -v` passed, including missing source/backup files, injected online-backup and restore-copy failures, corruption/tamper detection, no-clobber race, retention isolation, persistent-volume validation, and synthetic record preservation. Previous exact-head workflow `52219488987` passed 13 tests on the preceding PR #64 head.
- **Test limitations:** CI ran the dedicated backup/restore suite only; it does not prove the complete backend regression suite, actual selected-host systemd execution, backup encryption/off-host replication, alert delivery, or an operational restore rehearsal.
- **Operational blockers:** No deployment host/runtime was configured or changed. The README supplies a systemd service/timer pattern and sanitized `OnFailure` notifier contract, but no unit or alert integration is installed. The daily 02:00 timer is an example only, not an approved cadence. Retention default 14 is configurable but not an approved policy. RPO/RTO, backup owner/access policy, encryption, off-host replication, successful scheduled backup, failure notification receipt, and selected-host restore rehearsal remain to be set and evidenced. Production database was not accessed or overwritten.
- **Dependencies:** Select the actual host and persistent-volume/backup destination; approve cadence, retention, RPO/RTO and access/encryption policy; install and verify systemd timer and alert integration; perform a synthetic/disposable restore rehearsal on that host. Review PR #64 before merge. Reconcile duplicate PR #121 with its owner; do not merge it as a second copy.
- **Physical testing required:** No. Synthetic SQLite fixtures and source/CI inspection only. No production restore, deployment, live charge, serial write, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `backend/tests/test_backup.py` on PR #64 branch; `JUICED_PROJECT_STATUS.md` on `main`. No backup runtime implementation changed in this session.
- **Git commit / PR:** Test commit/current PR #64 head `c3977dbebc2c103d11869982af772ca96dd4dd1c`; PR #64; exact-head workflow `52221358356`; job `161487802864`. Duplicate PR #121 head `f4d898a066e2d27362c9a69598ed06ccfe2bb16a`. Canonical status update revision 081.
- **Progress impact:** No weighted area or overall completion increase. PR #64 remains open/draft and host-level operational acceptance is incomplete. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — C2 location, machine, and bank assignment contract expansion (revision 082)

- **Task ID:** C2 — field-level request/response schemas and observed-status conformance. This session expanded the existing PR #122 contract suite across location update, machine assignment, and bank assignment; broader route coverage remains in progress.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Additional OpenAPI schemas, assertions, and runtime regression cases committed to existing draft PR #122 branch; exact-head CI passed.
- **Completion evidence:** Re-fetched canonical revision 081 before update. Confirmed PR #122 remained open/draft, unassigned, and at head `acbde03f0bad28cb9ada2a3682d21de09b7e7105` before edits. Compared the active handler branches in `backend/app.py` against OpenAPI. Added request/response schemas for location update (name required; timezone/status defaults and limits; 200/400/404/409), machine assignment (optional nullable location_id and nullable response; 200/404), and bank assignment (serial number required; optional machine and slot; hardware-control false; 200/400/404/409). Added tests for these schema contracts. Added runtime regression cases confirming invalid location updates return 400, duplicate location names return 409, invalid bank slots return 400, missing banks/machines return 404, and the existing collision test returns 409.
- **Tests performed:** Ran exact-head backend workflow `52221391606` and inspected every job step and test summary. Re-fetched PR #122 current head and workflow metadata.
- **Test results:** Workflow `52221391606` completed SUCCESS on exact PR #122 head `d64f65c845ca93ce1bff32d5ed189b21274d4fc4`; all 68 backend regression/OpenAPI contract tests passed. New `test_location_update_and_machine_assignment_contracts_match_handler`, `test_bank_assignment_contract_matches_inventory_handler`, `test_bank_assignment_rejects_invalid_slot_and_unknown_references`, and `test_location_update_rejects_invalid_and_duplicate_values` passed.
- **Remaining dependencies:** Continue C2 across campaign status/ad-events, maintenance/support, reports, customer history, and other remaining routes. Compare documented statuses against actual handler responses and existing runtime tests. Issue #55 remains open. PR #122 remains open/draft; this work is verified in an open PR, not merged-main completion.
- **Physical testing required:** No. OpenAPI documentation and backend regression tests only. No credentials exposed, no payments, no serial access/writes, no hardware dispatch, no battery release, and no production deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/openapi.yaml`, `backend/tests/test_openapi_contract.py`, and `backend/tests/test_flow.py` on PR #122 branch; this canonical status file on main.
- **Git commit / PR:** OpenAPI commits `897e31ebd6c0ede19e37caf16cdac3ee374fa834` and `b1fb65ca4e8e0595bb0fba8b63ae504c9c91ea8b`; contract-test commit `089c56cff37a74e8bec4c38ad1ffa530501a5566`; runtime-test/current PR #122 head `d64f65c845ca93ce1bff32d5ed189b21274d4fc4`; workflow `52221391606`; job `161487909241`; Issue #55 comment `8138624916`.
- **Progress impact:** No weighted area or overall completion increase. C2 remains partial and PR #122 remains open/draft. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — active workstream table integrity repair (revision 083)

- **Task:** Restore adjacent active workstream entries while preserving the updated backup/restore row.
- **Responsible area:** Project coordination / canonical status integrity.
- **Status:** Completed; PR #117, PR #84, and customer kiosk workstream rows are restored in the active-workstream table.
- **Completion evidence:** Re-fetched canonical revision 082 before updating. Reinserted the latest previously recorded customer rental idempotency/migration row, owner dashboard security row, and customer kiosk shell row adjacent to the updated PR #64 / PR #121 entry. This is a documentation reconciliation only; no task state, owner, or completion estimate was changed.
- **Tests performed:** Re-read canonical status and verified the active workstream table content after update.
- **Test results:** Documentation-only integrity repair. No runtime test required.
- **Remaining dependencies:** Refresh all referenced PR heads and CI before future work on those assignments.
- **Physical testing required:** No. No hardware or production operations.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update revision 083 on `main`.
- **Progress impact:** No weighted area or overall completion change; official overall remains 60.1%.


## Session record — status table punctuation correction (revision 084)

- **Task:** Correct a punctuation typo in the restored PR #84 dependency row.
- **Status:** Completed; no underlying project data changed.
- **Completion evidence:** Re-fetched canonical revision 083 and corrected the extra closing parenthesis in the PR #84 parent-head reference.
- **Tests performed:** Re-read the affected active-workstream row after the update.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update revision 084 on `main`.
- **Progress impact:** No weighted area or overall completion change; official overall remains 60.1%.

 
## Session record — kiosk accessibility focus-stability fix and exact-head regression (revision 085)

- **Task ID:** A7 — Verify accessibility, zoom, keyboard navigation, and screen-reader behavior; Issue #48 / PR #65.
- **Responsible area:** Dashboard & business features; QA & security.
- **Status:** Automated source regression verified on the latest PR head; manual browser and physical-device acceptance remain outstanding.
- **Completion evidence:** Re-fetched the canonical status and current PR inventory before work. Confirmed Issue #48 remains open, PR #65 is the active implementation, and parallel PR #63 is closed as superseded. Reviewed PR #65's current kiosk markup, tests, manual checklist, and prior review. Found that timed ad rotation could remove the focused video or campaign link, interrupting keyboard and screen-reader use. Updated the existing PR #65 branch rather than creating a duplicate: rotation now cancels while the ad panel has focus, resumes after focus leaves, and rechecks focus before replacing media. Reduced-motion behavior remains unchanged. Existing narrow 520px reflow, accessible price button names/pressed state, polite atomic status regions, visible focus styling, descriptive ad links, and native video controls remain present.
- **Tests performed:** Read exact-head workflow logs for 52221470008, job 161488161536; reviewed updated kiosk HTML and the new regression test; checked current PR head and exact-head workflow association.
- **Test results:** Workflow 52221470008 completed SUCCESS on PR #65 head 4c840b7d2589532e32aad7eb4b32f80ada402119; all 7 test_kiosk_accessibility.py tests passed, including test_ad_rotation_never_removes_focused_media_or_link. Earlier workflow 52200615246 passed 6 tests on superseded head 61140e74c77e55eb86f40ce557b66d6b0b25f906; it is not used as validation for the new head.
- **Remaining dependencies:** Run browser-level accessibility scanning (axe/WCAG), actual keyboard-only navigation, screen-reader announcements, 200% zoom/reflow, reduced-motion and video-control checks in a real browser. Complete the same checklist on the physical TS58 and record observed results. Keep Issue #48 open until acceptance is complete. PR #65 remains open and unmerged.
- **Physical testing required:** Yes for final TS58 accessibility acceptance; no battery operation is required. No physical TS58 test was performed. No live charge, production deployment, serial write, battery release, or hardware dispatch was performed. Physical battery testing remains NO-GO.
- **Files changed:** backend/kiosk.html and backend/tests/test_kiosk_accessibility.py on PR #65 branch; JUICED_PROJECT_STATUS.md on main.
- **Git commit / PR:** Kiosk fix commit f67b3db8532bb3c31d668bce80606e07a9bc07f0; test commit 36eb528b78cf35e0549f14330568a6693fba3db0; template-literal correction commit 4c840b7d2589532e32aad7eb4b32f80ada402119; PR #65; exact-head workflow 52221470008.
- **Progress impact:** No weighted area or overall completion increase. A7 remains in progress pending manual browser and physical TS58 acceptance. Official overall remains 60.1%; physical battery acceptance remains 0%.

## Session record — kiosk accessibility exact-head review (revision 086)

- **Task ID:** Workstream 9 — accessibility and kiosk usability verification; Issue #48 / PR #65.
- **Responsible area:** Android & kiosk; QA & security.
- **Status:** Current PR implementation and exact-head CI reviewed. A remaining browser-behavior verification gap was documented; no duplicate implementation or branch created.
- **Completion evidence:** Re-fetched canonical status revision 85 (last updated 2026-12-28 04:05:40 UTC) after a concurrent status update caused the first write to be rejected. Refreshed active PRs/issues/branches earlier in this session. PR #65 remains open, non-draft, based on `main`, current head `4c840b7d2589532e32aad7eb4b32f80ada402119`; Issue #48 remains open. PR #63 is closed, so its narrow-layout change is not an active competing implementation. Reviewed PR #65's kiosk changes and dedicated test workflow. Current source includes zoom-enabled viewport, accessible price-choice grouping and pressed state, polite status regions, visible focus styles, narrow viewport stacking, reduced-motion behavior, video controls, descriptive ad labels, and pause/resume logic intended to avoid rotating ad content while focus is inside the ad panel.
- **Tests performed:** Queried workflow runs for exact current PR #65 head and inspected job/step results. Read `backend/tests/test_kiosk_accessibility.py` on the PR branch and the PR diff. Posted review comment `8138645300` requesting a browser-level fake-timer regression for focused ad media/link retention and rotation resumption after blur, while preserving manual 200% zoom, keyboard-only, and screen-reader acceptance evidence.
- **Test results:** Kiosk accessibility workflow `52221470008` completed SUCCESS on exact head `4c840b7d2589532e32aad7eb4b32f80ada402119`; its single test step passed. The seven tests are source-string assertions, not DOM/browser execution. They do not prove timer behavior, actual focus retention, accessibility-tree output, contrast, or screen-reader usability. No axe/browser automation or physical TS58/manual assistive-technology test was run in this review.
- **Remaining dependencies:** Add a browser-level test with a controllable timer that focuses the campaign link/native video controls, advances beyond the rotation deadline, confirms the focused node and link semantics remain stable, then blurs and confirms rotation resumes. Complete documented manual acceptance at 200% zoom, keyboard-only operation, representative screen-reader flow, actual TS58 viewport/touch, contrast and target-size checks. Issue #48 remains open until acceptance evidence is recorded; PR #65 remains open and must not be treated as complete solely on source-level CI.
- **Physical testing required:** Manual display/interaction checks on the actual TS58 are required for final kiosk acceptance. No hardware commands, serial writes, battery release, live payments, or production deployment were performed. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only. No application code changed in this session.
- **Git commit / PR:** PR #65 head `4c840b7d2589532e32aad7eb4b32f80ada402119`; exact-head workflow `52221470008`; review comment `8138645300`; canonical status revision 086.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; PR #65 is open and browser/manual acceptance gates remain outstanding. Physical acceptance remains 0%.


## Session record — Release and deployment readiness audit (revision 087)

- **Task ID:** 10 — Release and Deployment Readiness Audit.
- **Responsible area:** Cross-workstream integration, Backend & API, Payments & Stripe, QA & security, deployment readiness.
- **Status:** Evidence-backed audit completed. No deployment, production configuration, live payment, or hardware action performed. This record is a release-gate assessment, not a release approval.
- **Canonical synchronization:** Re-fetched `main` and this canonical file immediately before update; prior revision 086, blob `8e36894de28cdd006db1fc0d388c916a03c82853`. Refreshed open PRs/issues, relevant branch/PR heads, and exact-head Actions runs. Official weighted completion remains 60.1%; no percentage change is justified.
- **Deployment topology finding:** Issue #23's read-only Render audit records two separate live services/databases. `juiced-stripe-staging` runs legacy branch `feature/stripe-terminal-sandbox` at recorded live deploy `892a504469dbc66f6d147c37691caac14cf07748`; its `JUICED_PAYMENT_DEVICE_TOKEN` is a payment-device bearer token, and its code lacks the newer `/api/v1/device/identity` and station-bound `DeviceCredential` provisioning flow. `juiced-api-5pii` runs `work/ts58-independent-hardware-probe` with station identity, but is a separate service/database without the matching Stripe configuration. No single selected staging service/database is evidenced as running the combined FastAPI station-authenticated Stripe flow. No secret values were read or copied.
- **Repository/source compatibility:** Default-branch `backend/app.py` is the legacy `JUICED/0.1` application using `JUICED_DB`; the newer FastAPI `backend/app/main.py` is on open draft PR #13's integration branch, identifies as version `0.2.0`, uses `DATABASE_URL`, and derives station identity from the hashed, revocable `DeviceCredential` record via `require_station_device`. PR #13 remains open/draft (head `50af3b84bda224a9f2a83f879bf35660206f8e05`; backend run `52200226763` and Android run `52200226684` passed). Passing CI on that branch does not mean it is deployed or merged to `main`.
- **Stripe/station configuration gates:** The FastAPI branch reads `STRIPE_SECRET_KEY` or `JUICED_STRIPE_SECRET_KEY`, `STRIPE_TERMINAL_LOCATION_ID` or `JUICED_STRIPE_TERMINAL_LOCATION_ID`, and `STRIPE_WEBHOOK_SECRET` or `JUICED_STRIPE_WEBHOOK_SECRET`; station provisioning additionally depends on `JUICED_ADMIN_TOKEN` and the selected database's `device_credentials`/machine rows. The legacy payment-device token is not a substitute for the station-bound token. Operator must select the service/database, verify the non-secret identity response and station binding, and confirm test-mode Stripe location/key/webhook configuration there. Do not alias tokens or copy secrets.
- **Stripe PR/CI reconciliation:** PR #99 head `55199c02cecbbe170067d39deaa3d3d49386acf7` backend run `52210752545` passed; PR #100 head `d9a649e65076237dbbff28e0afcbeba083ac0b00` run `52214887643` passed; PR #103 head `498ecef36d42d992c05ecb46eb3c9e491799579d` run `52212147524` passed. These are mocked backend suites on an open PR stack; they do not prove a real staging Terminal transaction or webhook delivery. PR #99 is based on the PR #13 integration branch; PR #103 is stacked on #99. Keep the hardware-release gate false.
- **Database/migration dependency finding:** PR #117 exact head `2f1f001bef5729dad4d9b6926f87d0e089912a13` passed backend run `52219036347`; it adds concurrent/restart idempotency and read-only migration preflight coverage but remains open/draft, with PR #25 station-isolation and PR #27 migration-0007 parity still part of Issue #20's dependency set. PR #90 credential-migration preflight is on a separate hardware branch and must be reconciled with the same selected migration chain. PR #76 adds migration `0008_stripe_fee_reconciliation.sql` at head `95ae2661e37ceccd912a07f3627e86ac13c3cee8`; no workflow was returned for that exact head. PR #97 adds `0009_stripe_adjustment_ledger.sql` at head `819c93f1ff869e584c4ef037b277fd52a75ab158`; run `52210134435` passed. PR #72 independently adds `0009_public_rental_rate_limits.sql` at head `52749a539bd1099784e98da4b8a816036d79c9af`; run `52198443688` passed. This is a verified migration-sequence collision: assign a unique forward sequence, update the canonical migration instructions/preflight, and test the combined chain on disposable PostgreSQL before any staging migration. No migration was applied.
- **Database target/backup finding:** FastAPI's `DATABASE_URL` defaults to local SQLite unless explicitly configured; its README describes PostgreSQL for the Compose deployment and a separate PostgreSQL logical-backup runbook. PR #64's current head `c3977dbebc2c103d11869982af772ca96dd4dd1c` passed SQLite backup/restore workflow `52221358356` (15 dedicated tests, including synthetic rental/payment-reference/inventory/audit preservation). This is not proof of PostgreSQL backup recovery. The PostgreSQL runbook leaves cadence, retention, encrypted off-host destination, RPO/RTO, host scheduler, alert delivery, and restore rehearsal as operator decisions. No systemd timer or alert integration is installed/evidenced; no selected-host backup rehearsal is recorded.
- **Android/customer readiness:** PR #116 Keystore tests passed Android run `52218021039` on head `5760c8175444507976139f2009b4c79506f13b36`; this is instrumentation evidence, not physical TS58 Android 10 acceptance. PR #119 head `0bd21321f0d5825c6b564727c7d81ba5efccdbb6` failed Android run `52218635852`; PR #124 stacked fix head `34357dc3fa31ad9859a6d073427ec77de6bcc74e` passed run `52219886763`. Preserve the dependency order: fix/green the parent or deliberately restructure the stack before merging. Issue #15 remains open for the full unattended customer kiosk lifecycle and physical TS58 acceptance.
- **API/dashboard security:** PR #122 current head `d64f65c845ca93ce1bff32d5ed189b21274d4fc4` passed backend contract/regression run `52221391606` (68 tests), but Issue #55 remains open for remaining route schemas/status conformance. PR #84 head `81ed2c152252d37fb0cd3a8f5fa4ce8ec0418ee1` passed workflow `52220770142` (static and Chromium safe-rendering/CSV tests), but depends on PR #42 head `3d476e67cb66ed6d0bc78ec21c111bd6ce4da9f0`, for which no PR workflow run was returned. PR #58 CSP remains report-only, open/draft, and has no workflow run; browser validation on the selected staging origin and a separate reviewed enforcement plan remain. PR #65 accessibility workflow `52200615246` passed on head `61140e74c77e55eb86f40ce557b66d6b0b25f906`; physical TS58, keyboard, screen-reader, and 200% zoom acceptance remain unverified.
- **Integration evidence boundary:** The passing runs above are isolated branch CI, instrumentation, or mocked tests. No evidence establishes one selected staging service/database running the merged FastAPI + station credential + customer checkout + Stripe Terminal + webhook stack. No real test-mode M2 transaction/webhook on the TS58, production rollback rehearsal, scheduled backup/alert proof, or physical dispense/return acceptance is claimed.
- **Prioritized release blockers and owners/acceptance:**
  1. **Select one canonical staging service and database** — owner: project operator + backend maintainer. Acceptance: documented exact service/branch/database, explicit API host/build environment, and non-secret identity response maps to the expected machine ID/station DID; wrong-station access is rejected.
  2. **Integrate and review the FastAPI station-authenticated Stripe stack** — owner: PR #13/#99/#100/#103 maintainers. Acceptance: dependency-ordered reviewed merge; same selected service runs customer catalog/rental, station auth, Terminal connection-token/PaymentIntent, signed webhook correlation, and hardware release remains disabled.
  3. **Resolve migration chain and idempotency rollout** — owner: PR #25/#27/#117/#72/#76/#97 maintainers. Acceptance: unique ordered migration numbers; fresh and existing disposable PostgreSQL upgrades; read-only preflight passes; cross-station, concurrent duplicate, retry and restart tests pass on exact merged head.
  4. **Complete staging Stripe configuration and sandbox proof** — owner: project operator + payments maintainer. Acceptance: separately configured test-mode secret, Terminal location, webhook signing secret, station-bound credential, successful controlled test transaction and verified webhook/rental correlation; no live charge.
  5. **Operationalize backups and recovery** — owner: deployment operator. Acceptance: choose PostgreSQL or SQLite according to the actual service, install the matching scheduler, define retention/RPO/RTO and encrypted off-host access, receive a tested failure alert, and complete a synthetic restore rehearsal preserving rentals, payment references, inventory, and audit history.
  6. **Close API/dashboard security gates** — owner: PR #42/#84/#58/#122 maintainers. Acceptance: exact-head parent/child CI and review in dependency order, remaining OpenAPI routes covered, CSP report-only reviewed against staging traffic and enforcement separately approved.
  7. **Complete Android customer and accessibility acceptance** — owner: Android maintainers + physical-device operator. Acceptance: resolve PR #119/#124 merge/CI order, full customer checkout state/retry tests, and manual TS58 Android 10 acceptance at device resolution/orientation, 200% zoom, keyboard and screen reader; record physical evidence.
  8. **Complete production operations gates** — owner: deployment/release operator. Acceptance: TLS and managed-secret configuration, migrations and backup verified, privacy-safe monitoring/alert thresholds, rollback and artifact provenance documented, reviewer approvals captured, and staging E2E acceptance signed off. Production remains prohibited until separately approved.
- **Next unblocked task:** Operator decision to designate the canonical staging service/database (Blocker 1). In parallel, PR maintainers can resolve the migration-0009 collision and run exact-head validation; do not deploy or migrate while the service/database target remains ambiguous.
- **Tests performed:** Read-only GitHub repository/status/issue/PR/branch/source/patch and exact-head workflow queries; source inspection of legacy `backend/app.py`, FastAPI `backend/app/main.py`, `security.py`, `models.py`, `database.py`, backend README, PostgreSQL backup runbook, and PR #64 backup utility. No local test execution or deployment operation was performed by this audit.
- **Test results:** Exact-head workflow results and limitations are enumerated above. No production, live Stripe, physical-device, or real hardware acceptance is claimed.
- **Remaining dependencies:** All blockers above; canonical overall completion remains 60.1% and physical acceptance remains 0%.
- **Physical testing required:** No for this audit. Physical battery testing remains NO-GO; no serial writes, hardware dispatch, battery release, live charges, production deployment, or production database changes were performed.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status revision 087 on `main`; status commit `3a3a13e188a58eaf6485d731cc724dcc0b6c43bf` (superseded only by this metadata correction).
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1%; physical acceptance remains 0%.

## Session record — C2 campaign status and ad-event contract expansion (revision 088)

- **Task ID:** C2 — field-level request/response schemas and observed-status conformance; campaign status and targeted ad-event operations now have request/response schemas and focused runtime status coverage. Broader API route coverage remains in progress.
- **Responsible area:** Backend & API; QA & security; Dashboard & business features.
- **Status:** Added OpenAPI schemas and assertions plus runtime regression cases on existing draft PR #122; exact-head CI passed.
- **Completion evidence:** Re-fetched canonical revision 087 before updating. Confirmed PR #122 was open/draft, unassigned, and at head `d64f65c845ca93ce1bff32d5ed189b21274d4fc4` before edits. Compared campaign status and ad-event handler validation and JSON responses in main `backend/app.py`. Added campaign status request/response schemas for allowed states and documented 200/400/404 outcomes. Added ad-event request/response schemas for required campaign/machine/event identifiers, impression/click event types, optional 120-character session reference, and 201/400/403/404/409 outcomes. Added runtime tests for invalid campaign status (400), missing campaign (404), invalid event type (400), and missing campaign/machine (404); existing tests cover successful event creation (201), untargeted machine (403), and inactive campaign (409).
- **Tests performed:** Ran exact-head backend workflow `52221603467`; inspected all job steps and test log summary.
- **Test results:** Workflow `52221603467` completed SUCCESS on exact PR #122 head `d141940c664713233467182f314fb970d8baa32f`; all 70 backend regression/OpenAPI contract tests passed, including `test_campaign_status_and_ad_event_contracts_match_handler` and `test_campaign_status_and_ad_events_reject_invalid_or_missing_references`.
- **Remaining dependencies:** Continue C2 for maintenance/support workflows, reports, customer history, overdue preview, extension quote, bank registration/heartbeat, and other remaining routes; validate documented statuses against runtime outcomes. Issue #55 remains open. PR #122 remains open/draft and no merge is performed.
- **Physical testing required:** No. Documentation and automated backend regression tests only. No credentials exposed, no payments, no serial access/writes, no hardware dispatch, no battery release, and no production deployment. Physical battery testing remains NO-GO.
- **Files changed:** `backend/openapi.yaml`, `backend/tests/test_openapi_contract.py`, and `backend/tests/test_flow.py` on PR #122 branch; this canonical status file on main.
- **Git commit / PR:** OpenAPI commit `f9fbba309f09ef5ae835f664f2011fe75be48e64`; contract-test commit `ed305e5a3627b2eb9d558c6929a3d3f75dbd5cba`; runtime-test/current PR #122 head `d141940c664713233467182f314fb970d8baa32f`; workflow `52221603467`; job `161488587797`; Issue #55 comment `8138659707`.
- **Progress impact:** No weighted area or overall completion increase. C2 remains partial and PR #122 remains open/draft. Official overall remains 60.1%; physical acceptance remains 0%.


## Session record — release and deployment readiness audit (revision 089)

- **Task IDs:** G1–G5 blocked with deployment/database/credential/payment evidence; G6 in progress; G7 blocked; G8 in progress but operational acceptance unverified. Related gates: B4/B5, C7, E6, E7, and hardware F7/F8 remain gated as previously recorded.
- **Responsible area:** Cross-workstream release engineering; backend/database; payments; Android; operations; QA/security.
- **Status:** Evidence-backed release audit completed and committed as `docs/RELEASE_READINESS_AUDIT_2026-12-28.md`. Release decision: NO-GO for production and no claim of unified staging acceptance.
- **Completion evidence:** Read the canonical file at revision 088 before writing. Refreshed main and relevant PR heads. Inspected Render workspace services, service deployment metadata, service-level environment-variable key names (never values), PostgreSQL instance metadata, and read-only PostgreSQL schema metadata. Identified separate legacy SQLite `juiced-stripe-staging` and FastAPI `juiced-api-5pii` services; the FastAPI service's deployed commit `ee121d19b819c2352d4afaf14801af503cf6edc1` is behind its branch HEAD `bf53a11a48f09c5e5ddc5318f8232e5221ecef58`. Identified mismatched FastAPI Stripe environment names, unproven station credential, ambiguous database linkage, absent migration version table, missing `customer_rental_requests`, divergent migration 0007 definitions, and no Render cron job. Render's direct environment-key listing excludes environment-group variables; secret values were not accessed. PR #99/#103/#13/#94/#17 exact-head checks passed on their recorded SHAs; PR #64 current head `c3977dbebc2c103d11869982af772ca96dd4dd1c` has successful backup/restore runs `52221358356` and `52221349309`; no exact-head check was found for PR #121 current head `f4d898a066e2d27362c9a69598ed06ccfe2bb16a`.
- **Tests performed:** Read-only repository/PR/branch/CI inspection; Render workspace/service/deployment inspection; read-only PostgreSQL `information_schema` queries. No application test suite was run as part of this audit.
- **Test results:** Component CI successes are listed in the report; none establishes cross-service end-to-end staging acceptance. The Render API and worker deployments are marked live by Render, but the API deployment is behind its configured branch head. No test-mode reader transaction, signed webhook acceptance, or kiosk-to-dashboard end-to-end result was verified.
- **Remaining dependencies:** Select one canonical FastAPI staging service and release branch; rebase/merge the dependency chain; confirm the exact database target and ownership; establish migration baseline/version tracking and resolve the 0007 collision; configure exact Stripe test-mode secret/location/webhook names; provision and verify station-bound credential; validate APK target/signature/provenance and TS58 install; run end-to-end test-mode acceptance; configure a Render Cron Job or approved external backup scheduler with tested alerts and synthetic restore; verify monitoring, rollback, database access controls, and operator readiness. Keep hardware dispatch disabled and production deployment blocked.
- **Physical testing required:** No for this audit. No serial writes, hardware dispatch, battery release, live Stripe charge, production deployment, environment update, credential rotation, or database mutation occurred. Physical battery testing remains NO-GO.
- **Files changed:** `docs/RELEASE_READINESS_AUDIT_2026-12-28.md`; `JUICED_PROJECT_STATUS.md`.
- **Git commit / PR:** Audit report commit `803b4942ba4aa15ada8c0376feb138e72cb9438e` on main. Canonical status update is this revision 089.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1% provisional; this audit records blockers and evidence only.


## Session record — station credential Android verification (revision 090)

- **Task:** Continue station-bound credential integration audit without duplicating active work.
- **Responsible area:** Android / backend security / release verification.
- **Status:** Exact-head CI verification completed for PR #116; no merge, provisioning, or deployment performed.
- **Evidence:** Refreshed the canonical status file and current PR/branch metadata. PR #116 remains open/draft on base `integration/pricing-webhook-safe`, head `5760c8175444507976139f2009b4c79506f13b36`. Exact-head Android workflow `52218021039` completed successfully. Job `161477112058` reports 32/32 Android instrumentation tests passed, including all six `DeviceCredentialStoreTest` tests; emulator smoke test and TS58 protocol unit tests passed; report artifact `18019356436` uploaded. PR #90 exact-head backend workflow `52201861991` passed, but PR #90 is still open/draft and GitHub reports it not mergeable; its base is `work/ts58-independent-hardware-probe`, so it must not be treated as merged into the active integration branch.
- **Tests performed:** Read PR #116 diff, fetched exact-head workflow runs, job steps and logs; confirmed instrumentation output explicitly reports 32 total, 32 passed, zero failed. Read PR #90 metadata and exact-head workflow result.
- **Test result:** Android credential storage CI is green at the exact PR head. This is emulator CI evidence only; it does not prove the physical TS58 Android 10 keystore path, live station provisioning, or staging service compatibility.
- **Dependencies / next work:** Reconcile migration PR #90's non-mergeable branch relationship against the active integration branch; verify the actual migration chain and backend schema preflight on the integration head; then inspect the station provisioning client flow and prove one-time token handoff into Android Keystore without exposing token values. Do not create a parallel credential system or duplicate PR #116.
- **Physical testing required:** No for this CI audit. No credentials provisioned, no live API configuration changed, no payment, serial access/write, hardware dispatch, battery release, or production deployment. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** This canonical status update on `main`; commit SHA returned by GitHub after update.
- **Progress impact:** No weighted area or overall completion increase. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session addendum — migration sequence collision confirmed (revision 091)

- **Finding:** PR #90's branch contains `0007_machine_hardware_identity.sql`, while the active `integration/pricing-webhook-safe` branch contains `0007_customer_rental_requests.sql`. Both are distinct, non-idempotent migration 0007 files. The active branch's ORM model includes `CustomerRentalRequest` but does not include the hardware identity columns; the PR #90 branch's migration adds `hardware_model` and `hardware_serial_number` plus a unique serial index. PR #90 targets `work/ts58-independent-hardware-probe`, is reported non-mergeable, and is not a direct child of the active integration branch. Do not merge or renumber blindly: establish a single ordered migration ledger and reconcile the hardware identity schema with the rental idempotency migration first.
- **Issue relationship:** Issue #19 remains open. PR #90 addresses the migration instructions/preflight, but its current branch layout does not safely resolve the active branch's 0007 naming collision.
- **Impact:** No runtime changes and no percentage increase. No database was migrated or mutated. Physical testing remains NO-GO.


## Session record — customer rental migration/preflight follow-through (revision 092)

- **Task:** Continue migration reconciliation without duplicating active work. Refreshed the canonical status, open PRs/issues, branch heads, and exact-head CI before inspection.
- **Current integration base:** `integration/pricing-webhook-safe` HEAD is `50af3b84bda224a9f2a83f879bf35660206f8e05`.
- **PR #27 — migration DDL parity:** Open/draft, base is the current integration HEAD, head `432272dacf07b5f70129a89d454a29acd2828914`. It changes only `0007_customer_rental_requests.sql`: changes BIGSERIAL to SERIAL to match SQLAlchemy Integer and makes the station/idempotency pair a named table UNIQUE constraint matching ORM metadata. Exact-head backend workflow `52197114163` passed; logs report 77 tests passed and HTTP smoke test passed. GitHub currently reports PR not mergeable; do not merge until conflict status is resolved.
- **PR #117 — Issue #20 coverage:** Open/draft and mergeable, based on current integration HEAD, head `2f1f001bef5729dad4d9b6926f87d0e089912a13`. Adds concurrent duplicate request coverage, restart durability, and a read-only schema preflight for customer rental idempotency; README now documents the preflight and fail-closed rollout. Exact-head backend workflow `52219036347` passed; logs report 94 tests passed and HTTP smoke test passed. PR #117 explicitly depends on separate PR #27 migration parity and PR #25 station isolation. Do not claim the work is merged or deployed.
- **PR #90 — station credential migration:** Still open/draft and non-mergeable; its base remains `work/ts58-independent-hardware-probe`, not the active integration branch. Its branch's migration 0007 is hardware identity, while integration's 0007 is customer rental idempotency. Its exact-head CI `52201861991` passed, but the branch is not integrated. Issue #19 remains open. Do not apply PR #90's migration 0007 on the active integration branch; any hardware-identity migration needed there must be separately renumbered after reviewing the integrated migration ledger and confirming it is still required.
- **Issue #20:** Remains open. PR #117 materially covers concurrency/restart/preflight acceptance, but it is still open and depends on PR #27 and PR #25.
- **Tests/evidence:** Read PR metadata, diffs, changed-file lists, exact-head workflow records and job logs. Confirmed 77/77 tests for PR #27 and 94/94 for PR #117; both logs include passing HTTP smoke tests. No tests were run locally and no database was mutated.
- **Next dependency:** Resolve PR #27's reported merge conflict, then review/merge only in dependency order with PR #25 station isolation and PR #117 coverage. Separately reconcile issue #19's migration-0006 preflight against the current integration branch; avoid colliding migration numbers and keep all schema checks read-only until a planned staging migration.
- **Safety:** No live API environment changes, credential provisioning/rotation, payment, production deployment, database migration, serial writes, hardware dispatch, or battery release. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** Canonical status update on `main`; commit SHA returned after update.
- **Progress impact:** No weighted completion increase. Overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — supplier APK native UART safety review (revision 093)

- **Task:** Continue the supplier APK static review and compare the vendor serial implementation with JUICED's independent read-only transport.
- **Responsible area:** Hardware & serial communication; QA / release safety.
- **Status:** Static review documented on the shared TS58 investigation branch; no live hardware access or runtime change.
- **Evidence:** Reopened the exact user-uploaded `ChargerPos.BS.T.26.09.1.apk(2).zip`; SHA-256: `d3ecbfbece1a023b37fe3d9ca20761498b953dcc8d163586a44b6fd0c4648a40`. DEX strings confirm the TaskSeries1/SeriesService symbols and serial-path candidates including `/dev/ttyS7` and `/dev/ttyS1`. The existing method-body review on the TS58 branch records SeriesService configuring `/dev/ttyS7` at 115200 baud; this is software configuration evidence only, not physical controller mapping. ARM64 `libserial_port.so` exports the SerialPort JNI open/close methods. Static disassembly shows the open function ORs caller flags with `0x2` (Linux/Android `O_RDWR`) before POSIX open and then calls `tcgetattr`, `cfmakeraw`, `cfsetispeed`, `cfsetospeed`, and `tcsetattr`. Therefore the vendor JNI library is write-capable and mutates TTY settings; it must not be reused for JUICED passive capture. JUICED's separate native transport remains `O_RDONLY`, inspect-only, and contains no `tcsetattr` or serial-write path.
- **Repository changes:** Added the native-library access-mode/termios finding, artifact SHA-256, and evidence limits to `docs/TS58_INDEPENDENT_CONTROL_INVESTIGATION.md` on the shared branch. Commit: `c48d21ff54680e605343a94d9b14862fdbe9b2e8`. PR #2 and PR #3 both now reference that same branch head; both remain open/draft, and PR #3 remains non-mergeable.
- **Tests performed:** ZIP inventory and SHA-256; DEX string inspection; ARM64 ELF symbol and disassembly inspection; read-only source review of JUICED's UART transport and termios policy; refreshed PR/branch/workflow metadata.
- **Test results:** Documentation-only commit; no application tests were run for this documentation change. On predecessor head `bf53a11a48f09c5e5ddc5318f8232e5221ecef58`, backend workflow `52217225703` passed and Android workflow `52217225690` was skipped. No exact-head Android pass is established for the new documentation commit; do not infer it. No workflow run was returned for the documentation-only commit at the time of this update.
- **Remaining dependencies:** Obtain supplier approval for one exact port and independently confirm supplier-service shutdown; establish physical controller mapping; capture approved receive-only bytes; verify inbound framing and acknowledgement semantics offline; complete exact-head Android CI/provenance and TS58 install checks. PR #2/#3 are two review views of one shared implementation and must be counted once.
- **Physical testing required:** No for this static review. Physical battery testing remains NO-GO. No serial access, serial writes, dispatch, battery release/return, live Stripe charge, production deployment, or secret extraction occurred.
- **Files changed:** `docs/TS58_INDEPENDENT_CONTROL_INVESTIGATION.md` on the shared hardware branch; `JUICED_PROJECT_STATUS.md` on main.
- **Git commit / PR:** Investigation documentation commit `c48d21ff54680e605343a94d9b14862fdbe9b2e8` on the shared PR #2/#3 branch; this canonical status update on main.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — exact-head TS58 Android and backend CI verification (revision 094)

- **Task:** Continue the TS58 hardware-driver work by verifying the repaired Android workflow on the exact shared PR head, inspecting full job results and test logs, and reconciling this evidence into the canonical status.
- **Responsible area:** Android & kiosk; hardware & serial communication; QA / release safety; project coordination.
- **Status:** Exact-head Android and backend CI both completed successfully.
- **Exact source head:** `6ff2a2ac0b74587f0a6fc6ce2999fec1647582b2` on `work/ts58-independent-hardware-probe`. PR #2 (base `work/backend-test-coverage`) and PR #3 (base `main`) remain open/draft and share this same head. They are two review views of one implementation and must be counted once. PR #2 reports mergeable; PR #3 currently reports non-mergeable. Neither was merged.
- **Android CI:** Workflow run [52243569870](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52243569870) completed SUCCESS on the exact head. Job `build` completed SUCCESS. Exact-source checkout, Java/Gradle/SDK setup, KVM, fail-closed UART byte-preservation policy, native ABI/build, TS58 protocol unit tests, debug APK packaging, APK signature/provenance verification, emulator smoke test, and instrumentation report upload all completed successfully. Emulator instrumentation log reports **28 tests, 28 passed**. The log separately reports HTTPS station identity/API integration, sandbox-only Terminal endpoint behavior without live charges, rejection of non-HTTPS API endpoints before credential transmission, diagnostic-screen smoke cases, and durable station-command journal/outbox recovery cases as passed.
- **APK provenance:** Workflow verifier reported expected native ABI `armeabi-v7a`, APK SHA-256 `79d94b2e01c7c26e47786d52bf29b254637e6518b926e54b3e60bd5dd93f97a8`, and signer-certificate SHA-256 `f59b939421d4617b4db9fa4bd3f3fb6f5b78c2b756d50592208d765bb7a704c9`. APK artifact `juiced-android-kiosk-debug` (artifact ID `18029660807`) and provenance artifact `juiced-ts58-apk-provenance` (artifact ID `18029556656`) were uploaded by this same run. Instrumentation report artifact `18028393359` was uploaded. These are CI artifacts; no claim is made that the APK has been installed or accepted on the physical TS58.
- **Backend CI:** Workflow run [52243569864](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52243569864) completed SUCCESS on the same exact head. Backend tests, real HTTP station API smoke test, container image build, Docker Compose validation, and Compose model checks passed.
- **Workflow repair validation:** Commit `6ff2a2ac0b74587f0a6fc6ce2999fec1647582b2` removes the PR-base conditional that skipped the stacked PR view, keys concurrency by exact source SHA, and explicitly checks out the PR head SHA. The observed run confirms the workflow now executes on the shared source head instead of skipping PR #2.
- **Known build note:** Gradle emitted a warning that the app's packaged native libraries are 32-bit `armeabi-v7a`; this is the intended TS58 ABI gate in this workflow, not evidence of 64-bit TS58 support. Do not claim 64-bit ABI coverage for the JUICED native driver.
- **Remaining dependencies:** Download and independently hash-check the exact CI APK/provenance artifacts; install that exact artifact on the physical TS58 and perform only approved non-actuating HTTPS staging/API checks. Supplier authorization, supplier-service shutdown, physical controller-port mapping, approved receive capture, inbound framing/checksum/acknowledgement semantics, and supervised physical acceptance remain outstanding. Review PR #3's non-mergeable state and dependency stack before any merge consideration.
- **Tests/evidence:** Refreshed canonical file, main branch, shared branch, PR #2/#3 metadata, open issues, exact-head workflow records, all Android workflow steps, backend workflow steps, and full Android job log. Verified 28/28 Android instrumentation tests from the XML reporter line in the job log and verified APK/provenance SHA-256 values emitted by the workflow verifier. No local tests were run.
- **Physical testing required:** No physical hardware access was performed. Physical battery testing remains NO-GO. No serial reads/writes, hardware dispatch, battery release/return, live Stripe charges, or production deployment occurred.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this status update; Android workflow repair already exists on the shared branch.
- **Git commit / PR:** Android workflow repair commit `6ff2a2ac0b74587f0a6fc6ce2999fec1647582b2`; CI run #52243569870 and backend run #52243569864; PRs #2/#3.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — APK provenance source-commit correction (revision 095)

- **Task:** Inspect the actual APK and provenance artifacts from the successful exact-head CI run, independently verify the APK digest, and correct the provenance source-commit field.
- **Responsible area:** Android & kiosk; QA / release provenance.
- **Status:** Provenance defect identified and fixed on the shared TS58 branch; validation workflow for the fix is running.
- **Prior exact-head evidence:** On source head `6ff2a2ac0b74587f0a6fc6ce2999fec1647582b2`, Android workflow [52243569870](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52243569870) and backend workflow [52243569864](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52243569864) both completed SUCCESS. Android instrumentation reported 28/28 passed. Downloaded the APK artifact and provenance artifact from run 52243569870. Independently extracted the APK and calculated SHA-256 `79d94b2e01c7c26e47786d52bf29b254637e6518b926e54b3e60bd5dd93f97a8`, matching the provenance file exactly. Provenance also reported application ID `com.juiced.payments`, version `0.1.1-diagnostic`, version code 2, expected ABI `armeabi-v7a`, signer-certificate SHA-256 `f59b939421d4617b4db9fa4bd3f3fb6f5b78c2b756d50592208d765bb7a704c9`, and signature verification PASS.
- **Defect:** The workflow explicitly checked out `github.event.pull_request.head.sha`, but passed `github.sha` as `JUICED_BUILD_COMMIT`. For a pull_request event, `github.sha` is GitHub's synthetic PR merge commit. The downloaded provenance therefore reported build/source commit `e998bef6a02d0329602a4aba415281eae20ebbff` (merge of source `6ff2a2a` into base `e48b42b`) while the checked-out source and PR head were `6ff2a2ac0b74587f0a6fc6ce2999fec1647582b2`. The APK digest itself matched, but the build/source identity field was misleading and required correction.
- **Fix:** Updated `.github/workflows/android-kiosk.yml` so `JUICED_BUILD_COMMIT` uses the same `github.event.pull_request.head.sha || github.sha` expression as the explicit checkout and PR-head field. This makes the provenance source/build identity correspond to the source commit actually checked out. Commit: `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`.
- **Validation in progress:** Exact-head Android workflow run `52340357618` and backend workflow run `52340357629` were observed on new head `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`. Android job had checked out the exact source head and was setting up Gradle; backend run was queued at the time of this record. No pass is claimed yet for the provenance correction.
- **Remaining dependencies:** Wait for both workflows on `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`; download the new provenance and APK artifacts; verify that the provenance `build_commit` and `source_commit` equal the PR head and independently recompute the APK SHA-256. Then install the exact verified artifact on physical TS58 for approved non-actuating staging checks only. Supplier approval, controller mapping, receive framing/acknowledgement semantics, and physical acceptance remain blocked.
- **Tests/evidence:** Inspected exact workflow and verifier source; downloaded/extracted provenance ZIP and APK ZIP; independently recomputed APK SHA-256 with system `sha256sum`; inspected GitHub commit metadata showing the old provenance build commit was a synthetic merge commit; verified new workflow diff and exact-head run creation.
- **Known build note:** CI emitted the existing warning that the app contains 32-bit `armeabi-v7a` native libraries; the TS58 target ABI check passed. This does not establish 64-bit TS58 support.
- **Physical testing required:** No physical hardware action. Physical battery testing remains NO-GO. No serial reads/writes, hardware dispatch, battery release/return, live Stripe charges, or production deployment occurred.
- **Files changed:** `.github/workflows/android-kiosk.yml` on the shared branch; `JUICED_PROJECT_STATUS.md` on main.
- **Git commit / PR:** Fix commit `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`, shared PRs #2/#3; CI runs #52340357618 and #52340357629.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — provenance-fix backend CI checkpoint (revision 096)

- **Task:** Refresh the new exact-head workflow results after the provenance correction.
- **Status:** Backend CI passed on the corrected source head; Android CI remains in progress.
- **Exact source head:** `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`, shared by PR #2 and PR #3.
- **Backend CI:** Run [52340357629](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52340357629) completed SUCCESS on the exact corrected head. Backend tests, HTTP station API smoke test, backend container image build, Docker Compose validation, and Compose model checks completed successfully.
- **Android CI:** Run [52340357618](https://github.com/jxyspersonal-ux/Juiced-platform/actions/runs/52340357618) is still in progress on the exact corrected head. Exact-source checkout, Java/Gradle setup, SDK verification, KVM, and fail-closed UART policy test have passed. The native ABI/APK build step is active; protocol tests, APK/provenance generation, emulator tests and instrumentation artifact upload have not yet been observed complete. No Android pass is claimed for the provenance fix at this checkpoint.
- **Remaining dependencies:** Wait for Android workflow completion; inspect its provenance artifact and confirm `build_commit` and `source_commit` now equal `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`; independently verify APK digest. Then complete approved non-actuating physical TS58 HTTPS staging checks. No physical battery testing.
- **Tests/evidence:** Refreshed run metadata and job steps for both workflows. Backend job reports all 12 steps completed successfully. Android job reports 7 of 18 steps completed and the native ABI/build step in progress.
- **Safety:** No hardware access, serial writes, dispatch, battery release/return, live Stripe charges, or production deployment.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only in this checkpoint.
- **Git commit / PR:** Status checkpoint on main; source fix remains commit `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8` in PRs #2/#3.
- **Progress impact:** No weighted completion increase. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — TS58 APK provenance check from CI logs (revision 097)

- **Task:** Check provenance of the corrected PR #2/#3 APK (F5/A6).
- **Responsible area:** Android & kiosk; hardware & serial communication; release safety.
- **Status:** Partly verified. The CI log evidence is consistent; the APK digest was not independently recomputed.
- **Synchronization:** Read revision 096, blob `21d196cc5a7069ab5910df88a3c3a85cba505518`, at `main` `f9e0f503a25efb8945d29284a0a180eae9c1d5d7`. Refreshed 69 open PRs, 27 open issues, all branch heads, and exact-head runs.
- **Evidence:** Android run `52340357618` (job `161881812821`) and backend run `52340357629` succeeded on `05fbb6a4e4b2cb63c99c37aab31f34e40e43b4b8`. The checkout step reports HEAD `05fbb6a`. The provenance step reports `build_commit`, `source_commit` and `pull_request_head_commit` all equal to that SHA; application ID `com.juiced.payments`; version `0.1.1-diagnostic` (code 2); expected ABI `armeabi-v7a`; signature verification PASS; APK SHA-256 `9f0e412f1af52608937c865774d7edcf0e1a3589bce867cca201607b637a8840`; signer certificate SHA-256 `97c98b0ca87336b89c1d3033277c18adafd8d2c0015b2b4c4e6c179662690b87`. Artifacts: APK `18070160370`, provenance `18069082318`, instrumentation reports `18070020709`.
- **Test results:** 28/28 emulator instrumentation tests completed with zero failures in that run.
- **Finding:** The signer certificate differs from the predecessor build (`f59b9394...04c9`). This is consistent with a debug key generated per CI run. Android refuses an in-place update across different signers, so a stable managed signing key (PR #17) is needed before relying on field updates.
- **Remaining dependencies:** Download artifact `18070160370` and recompute its SHA-256; this session's network policy blocked GitHub artifact storage. Do not install the APK on the strength of this record alone.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Files changed:** `JUICED_PROJECT_STATUS.md` only.
- **Git commit / PR:** PRs #2/#3 unchanged, open/draft.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — migration 0009 collision resolved on PR #72 (revision 098)

- **Task:** Give the migrations claimed by PR #72 and PR #97 unique numbers, and clear PR #72's merge conflict (C3/C6).
- **Responsible area:** Backend & API; QA & security.
- **Status:** VERIFIED IN OPEN PR. Not merged.
- **Change:** Merged `integration/pricing-webhook-safe` (`50af3b84`) into the PR #72 branch and kept both sides of the `test_api.py` conflict. Renamed `0009_public_rental_rate_limits.sql` to `0010_public_rental_rate_limits.sql`. PR #97 keeps `0009`, because it depends on PR #76's `0008` and PR #120's runbook names it; the rate-limit table is independent of both. Added `test_migration_sequence.py`, which rejects duplicate numbers and requires the README upgrade order to match the files present.
- **Migration ledger on the integration line:** `0002`-`0007` present; `0008` PR #76; `0009` PR #97; `0010` PR #72. The hardware branch's `0007_machine_hardware_identity.sql` still collides with integration's `0007` and needs a new number when it is ported.
- **Tests performed:** Applied `0002`-`0010` in order to a disposable local PostgreSQL 16 database holding one synthetic rental, and separately without `0008`/`0009`. The pre-`0002` base tables were reconstructed by hand from the ORM, so this is not a rehearsal against a real deployed schema. Ran 8 parallel sessions of 25 upserts using equivalent SQL.
- **Test results:** Both chains applied without error, the existing rental was preserved, and the counter ended at exactly 200. Exact-head backend run `52682387946` passed on `9706955f2857b2c58c179056d262e82b6d8f9711`: 95 tests passed, plus HTTP smoke, container build and Compose checks. GitHub now reports the PR mergeable and clean.
- **PR #25 / PR #27:** Rechecked. Integration already contains #27's effective DDL, and #117 already carries #25's isolation test. No work was duplicated; closing them is the owner's decision.
- **Remaining dependencies:** PR #72's description still says `0009`. `render.yaml` does not define `JUICED_RATE_LIMIT_HMAC_SECRET`; without it the quote and new-rental endpoints return 503 by design, so the owner must approve that setting before any staging deployment of this branch.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Files changed (PR #72 branch):** `backend/migrations/0010_public_rental_rate_limits.sql` (renamed), `backend/README.md`, `backend/tests/test_api.py`, `backend/tests/test_migration_sequence.py`, plus the integration merge.
- **Git commit / PR:** `9706955f2857b2c58c179056d262e82b6d8f9711`, PR #72.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — customer checkout stack reconciled on PR #86 (revision 099)

- **Task:** Reconcile PRs #119/#124 with #77/#86 and close the failed-durable-write test gap (A1/A2/A3, Issue #21).
- **Responsible area:** Android & kiosk; Payments & Stripe; QA.
- **Status:** VERIFIED IN OPEN PR. Not merged; Issue #21 remains open.
- **Finding:** #124 and #86 were each green alone but contradicted each other. #124 expected the create button to re-enable after rental creation; #86 keeps it locked until the backend reports a terminal state. Merging both would have failed CI.
- **Change:** Merged PR #124's head `34357dc3` (which contains #119 and current integration) into PR #86. Aligned that test with #86's locked behavior. Added an internal seam around the pre-request `commit()` and a test proving that a failed write sends no rental request and that a later successful write sends exactly one.
- **Test results:** Exact-head Android run `52682631739` passed on `584a8947d54e7d4facad58adf61fe0c272c4c5bb`: 42/42 emulator tests, zero failures, including the selected-plan `9.00` confirmation. Exact-head backend run `52682631740` passed: 85 tests plus HTTP smoke. No local Android build was run.
- **Remaining dependencies:** Real process-death/force-stop recovery, a failed-payment retry test proving the same rental and payment are reused, and physical TS58 acceptance. PR #86 still targets PR #77; until #77 merges, its diff also shows integration commits. After #86 is accepted, #119 and #124 are superseded; closing them is the owner's decision.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Files changed (PR #86 branch):** `MainActivity.kt`, `CheckoutPersistenceTest.kt`, `CustomerRentalUiTest.kt`, plus the merge.
- **Git commit / PR:** `584a8947d54e7d4facad58adf61fe0c272c4c5bb`, PR #86.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — PR #76 conflict resolution and settlement-data exposure fix (revision 100)

- **Task:** Make the Stripe fee-reconciliation PR #76 (owner of migration `0008`) mergeable and validated on its exact head (B7/D3/C6).
- **Responsible area:** Payments & Stripe; Backend & API; Dashboard; QA & security.
- **Status:** VERIFIED IN OPEN PR. Not merged.
- **Change:** Merged current integration into PR #76, keeping integration's request logging and read-only inventory register alongside #76's settlement report. Added `0008` to the README upgrade order.
- **Security finding and fix:** #76 added Stripe charge/BalanceTransaction IDs, fee, venue commission and JUICED net to the shared rental serializer, so station-authenticated rental creation and status responses would also have returned them. These fields are now returned only by the admin rental list. A regression test covers the station status, station create and admin list responses.
- **Commit-history correction:** Merge commit `11e7a4e6b9e19f9a7edc6f69ce691e16db9cd839` describes the serializer fix in its message but does not contain it. The fix and its test are in `6d36d4022110f2457ffa533559337cec241b7eb2`. History was not rewritten.
- **Test results:** Exact-head backend run `52683640528` passed on `6d36d4022110f2457ffa533559337cec241b7eb2`: 112 tests plus HTTP smoke, container build and Compose checks. Stripe responses are mocked. GitHub reports the PR mergeable and clean.
- **Stack merge simulation (read-only, no branch merged):** Starting from integration and merging in order, #117, #103, #100, #77, #86, #116, #111, #94 and #85 had no text conflicts. #76 and #72 each conflict with #117 only in the single README upgrade paragraph. #97 and #120 still carry the older #76 code and must take the new #76 head. #107 conflicts in `MainActivity.kt` once the checkout stack is in. A clean text merge is not a combined test pass.
- **Remaining dependencies:** An owner-approved merge order, then combined exact-head CI after each step. After #117 and #76, refresh #97/#120, then #72. PR #76 still needs a sandbox Stripe reconciliation on the selected staging service.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Files changed (PR #76 branch):** `backend/app/main.py`, `backend/dashboard/index.html`, `backend/README.md`, `backend/tests/test_fee_reconciliation_api.py`, plus the integration merge.
- **Git commit / PR:** `11e7a4e6b9e19f9a7edc6f69ce691e16db9cd839` and `6d36d4022110f2457ffa533559337cec241b7eb2`, PR #76.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — PRs #117 and #76 merged into integration; dependents refreshed (revision 101)

- **Task:** Carry out the owner-approved merge of PR #117, then PR #76, into `integration/pricing-webhook-safe`, and refresh the PRs that depend on them (B6/B7/C6).
- **Responsible area:** Backend & API; Payments & Stripe; QA & security.
- **Status:** Merged into the integration branch, NOT into `main`. Under this file's rules these tasks are therefore not COMPLETE.
- **Owner approval:** Given in the working chat on 2026-12-29 (America/Chicago) for these two merges and any fixes needed.
- **Merges:** PR #117 head `2f1f001b` merged as `b638cf774b182429881caad835d66790dca52852`. PR #76 took that base, had its README conflict resolved at `76a74392ef5190fa258b3eb32afdccc5c19cce8e`, and merged as `f1f6825ca5c3761f384abeb70caa254a39f8fbd9`. Both PRs were moved from draft to ready in order to merge.
- **CI after #117:** On `b638cf77`, backend run `52687101471` and Android run `52687101435` passed.
- **CI for #76 before merge:** On `76a74392`, backend run `52687701268` passed with 121 tests.
- **CI after #76:** On `f1f6825c`, backend run `52687866899` passed with 121 tests and Android run `52687866879` passed with 26 emulator tests.
- **PR #72 refreshed, not merged:** Head `7a9d00eada8c1c6fcc193293a1db143471deafdb`; run `52688539425` passed with 131 tests. The newly merged rental tests lacked the limiter secret and a valid client IP, so their fixtures were updated. Limiter behavior is unchanged.
- **PR #97 refreshed, not merged:** Head `7f636bbe978ed2fb33f6edab74c9ab161f3b7891`; run `52688528680` passed with 125 tests. Its base was changed from #76's merged branch to `integration/pricing-webhook-safe`.
- **PR #120 refreshed, not merged:** Head `9fd739c6f8390eac2e568b6c67d7409fe904d367`; run `52688532021` passed with 125 tests. Still stacked on #97.
- **Migration ledger:** Integration now holds `0002`-`0008`. `0009` is PR #97 and `0010` is PR #72. No migration was applied to a deployed database.
- **Remaining dependencies:** Owner approval for the next merges. Suggested order: Stripe Terminal #99, #103, #100; checkout #77, #86; then #97, #120, #72, with CI after each. #72 needs `JUICED_RATE_LIMIT_HMAC_SECRET` before any staging deployment. PR #25 and PR #27 are superseded by integration and can be closed by the owner. The canonical staging service is still unselected.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, or environment change occurred. Physical battery testing remains NO-GO.
- **Files changed:** Those in PRs #117 and #76; conflict and fixture updates on the #72, #97 and #120 branches; this file.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — eight PRs merged into integration: Terminal, checkout, ledger, rate limits (revision 102)

- **Task:** Carry out the owner-approved merge of PRs #99, #103, #100, #77, #86, #97, #120 and #72 into `integration/pricing-webhook-safe`, with CI after each (A1-A3, B3, B5, B8, C3, C6).
- **Responsible area:** Payments & Stripe; Android & kiosk; Backend & API; QA & security.
- **Status:** Merged into the integration branch, NOT into `main`. These tasks are therefore not COMPLETE under this file's rules.
- **Owner approval:** Given in the working chat on 2026-12-30 (America/Chicago). Draft PRs were marked ready and stacked PRs retargeted to integration in order to merge.

| PR | Merged head | Integration commit | Backend / Android run | Tests on integration |
|---|---|---|---|---|
| #99 | `5da27413` | `b31cfa82` | `52692418195` / `52692418203` | 125 backend, 26 emulator |
| #103 | `2c45c2b2` | `baef8c73` | `52693309860` / `52693309825` | 128 backend, 26 emulator |
| #100 | `2663145f` | `d23aa112` | `52694093056` / `52694092621` | 134 backend, 26 emulator |
| #77 | `85e5041b` | `0fd5ff11` | `52694862649` / `52694862655` | 134 backend, 30 emulator |
| #86 | `f977edda` | `d9f92995` | `52695802458` / `52695802481` | 134 backend, 42 emulator |
| #97 | `48f266a7` | `30b8e80f` | `52696634869` / `52696634929` | 138 backend, 42 emulator |
| #120 | `3c994a57` | `9998919e` | `52697645261` / `52697645202` | 138 backend, 42 emulator |
| #72 | `1cee4858` | `76c762aa` | `52698987153` / `52698987154` | 148 backend, 42 emulator |

- **Current integration head:** `76c762aa023f2e68ae64a13f627880e98d1547e3`. Every run in the table succeeded with zero failures.
- **Changes made while merging:** PR #100's PaymentIntent expectation now includes the station DID that #99 requires, plus two new cases proving a webhook with a wrong or missing station DID is rejected with no payment change and no hardware command.
- **Error and repair:** Commit `3501f55be4f4942463b14889c8473891a4a41942` was pushed to the PR #72 branch with an emptied `backend/README.md` and unresolved conflict markers in `models.py`. CI run `52697653264` failed on it. It was repaired by `1cee48584dc6eae0017872ca44ce45a2c5070661` (run `52698789188`, 148 tests) before the merge. The bad commit remains in history; it was never the integration head.
- **Superseded run:** Android run `52694864420` on #86 was cancelled by the workflow's concurrency rule; run `52694864634` on the same head passed 42/42.
- **Migration ledger:** Integration now holds `0002`-`0010` with unique numbers and an automated collision check. The actual files were applied in order to a disposable local PostgreSQL 16 database and the existing synthetic rental was preserved. The pre-`0002` tables were hand-reconstructed, so this is not a rehearsal against a deployed schema. No deployed database was migrated.
- **Still incomplete:** #97 supplies only the refund/dispute schema; webhook processing and reporting for Issue #95 remain. Issue #21 still needs true process-death and failed-payment-retry evidence. All Stripe tests are mocked.
- **Superseded PRs:** #119 is now closed because its commits are contained in integration. #124's changes are also in integration. #25 and #27 are superseded. Closing #124, #25 and #27 is the owner's decision.
- **Next unblocked work:** Android #116, #111, #107 (conflict expected in `MainActivity.kt`), #94 and #85.
- **Route to `main`:** PR #13 targets `integration/ts58-stripe-staging-compat`, which leads to `work/ts58-independent-hardware-probe`. Revision 087 records that branch as the Render source for `juiced-api-5pii`, so check its auto-deploy setting before any merge there. The hardware branch's `0007_machine_hardware_identity.sql` must be renumbered to `0011` or later first.
- **Blocked on owner:** Canonical staging service choice; `JUICED_RATE_LIMIT_HMAC_SECRET`, without which quotes and new rentals return 503; Stripe test-mode settings.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, or environment change occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — remaining integration PRs merged; legacy-server PRs identified (revision 103)

- **Task:** Merge the remaining applicable PRs into `integration/pricing-webhook-safe` (A4-A6, A8 first slice, B2, E4, E5, G8).
- **Responsible area:** Android & kiosk; Backend & API; QA & security.
- **Status:** Merged into the integration branch, NOT into `main`. These tasks are therefore not COMPLETE under this file's rules.
- **Owner approval:** On 2026-12-30 (America/Chicago) the owner approved merging #116, #111, #107, #94 and #85 and asked for everything to be completed. #92, #14 and #89 were merged under that broader instruction.

| PR | Integration commit | Backend / Android run | Result |
|---|---|---|---|
| #116 | `9561b991` | `52766988896` / `52766988940` | 148 backend, 48 emulator |
| #111 | `5a7a74fd` | `52768066598` / `52768066655` | 148 backend, 48 emulator |
| #107 | `dabb17fd` | `52769472124` / `52769472136` | 148 backend, 51 emulator |
| #94 | `d0e71509` | `52770828951` / `52770829094` | 148 backend, 53 emulator |
| #85 | `8eced92f` | `52772396303` / `52772396318` | 148 backend, 59 emulator |
| #92 | `c2b48023` | `52774142420` / `52774142396` | 149 backend, 59 emulator |
| #14 | `e307a7be` | `52775364071` / `52775364049` | 149 backend; Android cancelled (superseded) |
| #89 (includes #81) | `8655a5e0` | `52776272504` / `52776272674` | 155 backend, 59 emulator |

- **Current integration head:** `8655a5e093d4562824dc0b3470af67ed793e6932`; both workflows succeeded.
- **CI sequencing note:** #89 was merged before the Android run for #14 had finished, which cancelled that run. #14 changes only one documentation file, and the later run on `8655a5e0` covers both.
- **Fixes made before merging:**
  - #85 hard-coded `juiced-stripe-staging.onrender.com` and would have sent the station credential there. The customer screen now uses only the build-time host and sends nothing if none is set.
  - #85 crashed on a short administrator token, and with no server configured gave no way to provision a station. Both are fixed. With no server, diagnostics opens without an administrator check in developer and CI builds only; STAGING and PRODUCTION builds cannot be built without a host.
  - #94 accepted malformed addresses. Builds now require a plain HTTPS origin, checked by 13 accept/reject cases in CI, plus an on-screen host-label test.
  - #89: integration's existing request logging was kept instead of #81's. Request logs now record the route template rather than the concrete path, which could contain rental IDs, and no longer attach exception text or tracebacks.
- **Finding — PRs that target the old server:** `main` still holds the original standalone server (`backend/app.py`, SQLite, `backend/dashboard.html`, `backend/kiosk.html`). Integration uses the FastAPI service (`backend/app/`). These open PRs change the old server or its pages, tests or API document: #38, #39, #41, #42, #47, #52, #53, #58, #59, #64, #65, #70, #74, #75, #78, #80, #82, #84, #88, #121, #122. Merging them would not add those features to the FastAPI service. If FastAPI is canonical, each needs a check of whether FastAPI already covers it, then a port or closure. They were left unchanged.
- **Issue #22:** The code part is now in integration. Choosing the canonical staging host remains open.
- **Still incomplete:** The customer screen shows plans but its checkout is deliberately disabled; the working checkout flow is on the operator diagnostic screen. Refund/dispute webhook processing (#95), failed-payment retry and process-death evidence (#21), and all real Stripe test-mode evidence remain.
- **Not touched:** Hardware-branch PRs #2, #3, #9, #90, #101, #102, #105, #108 and #114, because revision 087 records that branch as a Render deployment source.
- **Superseded:** #25, #27 and #124 can be closed by the owner.
- **Blocked on owner:** Canonical server and staging service; Render auto-deploy status; `JUICED_RATE_LIMIT_HMAC_SECRET`; Stripe test-mode settings.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — supplier-parity test + customer tier checkout start (revision 104)

- **Task:** Using the supplier ChargerPos APK as the behavioral spec, prove JUICED does not reproduce the field failures, and let a customer start a rental by choosing a tier (A1/A2, B1).
- **Responsible area:** Payments & Stripe; Android & kiosk; QA.
- **Status:** Merged into `integration/pricing-webhook-safe`, NOT into `main`. Not COMPLETE under this file's rules.
- **Owner approval:** On 2026-12-30 the owner directed continuous work and confirmed the customer should choose between 30-minute and 1-hour (and 2-hour) tiers, with all-day withheld.

- **Field-failure diagnosis (supplier APK + owner video):** The supplier app drives each rental through its cloud at `coolinktech.com` (acts: `charging_rules`, `connection_token`, `create_paymentIntent`, `order_information`). The video shows `charging_rules:Failed` and `create_paymentIntent:Failed` then "There are no Rentable Power Banks". `coolinktech.com` currently serves only an empty "loading" shell. Conclusion: the supplier's backend, not the TS58 hardware, is failing for that device. This is evidence only; no supplier code was copied, and the serial/battery-release protocol was deliberately not reproduced.

- **PR #125 (merged, test-only):** `backend/tests/test_supplier_flow_compat.py` encodes the supplier flow as the spec and asserts JUICED answers each step with real data: a non-empty, correctly priced catalog (30_minutes=600, 1_hour=900, 2_hours=1500, usd), a Terminal connection token, a full create-rental to PaymentIntent path returning a client secret, and order status. Also asserts a live Stripe key is refused. Exact-head backend run `52809969828`: 159 passed. Stripe mocked.
- **PR #126 (merged):** Customer screen (`CustomerKioskActivity`) now turns a tier tap into a real checkout start: a "Rent for $X" button creates a server-priced rental via `POST /api/v1/device/rentals` with a stable rental ID and idempotency key, then prompts the customer to pay at the reader. The kiosk never submits an amount. A double tap or retry resolves to one rental. All-day stays withheld (duration filter keeps only 30/60/120). Two pre-existing no-controls tests were scoped to visible buttons because a hidden Rent button is now in the tree.
- **CI:** After both merges, integration head `b0940b3f135b6ac27db07a20e76bcab0988c682a`: backend and Android kiosk runs both green; Android reports 61 emulator tests, 0 failed, including `tappingRentStartsExactlyOneServerPricedRentalAndPromptsForTheReader`, `doubleTapRentCreatesOnlyOneRental`, and `verifiedStationShowsOnlyApprovedServerPricedPlansAndNeverCreatesARental`.

- **Still incomplete (genuinely blocked on owner/hardware):** Card collection at the reader from the customer screen needs the owner's Stripe test config, Terminal Location and a reader (M2 or simulated); it is not wired into the customer Activity yet. Battery release stays NO-GO behind the supplier protocol. Refund/dispute webhook processing (#95) and failed-payment/process-death recovery evidence (#21) remain.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — customer screen hands rental to the reader, or fails closed (revision 105)

- **Task:** After the tier checkout start, connect the customer screen to the Stripe Terminal reader so a customer can pay, with a safe fallback (A1, B3, B5).
- **Responsible area:** Android & kiosk; Payments & Stripe; QA.
- **Status:** Merged into `integration/pricing-webhook-safe` (PR #127), NOT into `main`. Not COMPLETE under this file's rules.
- **Change:** On a successful rental start, `CustomerKioskActivity` hands the rental id to the connected reader via `JuicedTerminalController.payRental`. When no reader is initialized/connected it fails closed: the rental still starts (an attendant can finish it from the operator screen) but the customer is never told to tap a card that cannot be read. The reader hand-off is isolated behind an internal `readerPaymentLauncher` seam, mirroring the existing `commitCheckoutIdentity` pattern.
- **Verifiable now (tested):** the hand-off receives the same rental id that was sent to the server; the reader-ready path shows the reader prompt; the no-reader path shows the attendant fallback and never claims payment; a double tap still creates one rental.
- **Not verifiable in CI (by design):** the real card collection calls the Stripe Terminal SDK, which needs the station's Stripe test key, a Terminal Location and a connected reader (M2 or Stripe's simulated reader). None are configured, so the default `launchReaderPayment` returns false in CI and on an unprovisioned station. This is isolated behind the seam and cannot run end to end until the owner supplies the Stripe test configuration and connects a reader.
- **CI:** Android run `52849795098` on `f9b1790d`: 62 emulator tests, 0 failed. After merge, integration head `113a7f6bc943b75a4350ffee26faa13a1d00323c`: backend and Android runs both green.
- **Remaining to make a customer payment actually complete:** owner Stripe test key + Terminal Location + connected reader; then Terminal initialization needs to happen on the customer path (today it is initialized from the operator screen). Battery release stays NO-GO behind the supplier protocol.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — refund/dispute/reversal adjustment ledger wired to the webhook (#95, revision 106)

- **Task:** Record refunds, disputes and reversals in the immutable adjustment ledger before reporting net proceeds (B8, Issue #95).
- **Responsible area:** Payments & Stripe; Backend & API; QA.
- **Status:** Merged into `integration/pricing-webhook-safe` (PR #128), NOT into `main`. Not COMPLETE under this file's rules.
- **Gap found:** PR #97 added the ledger tables and ORM models but nothing populated them; the Stripe webhook handled only `payment_intent.*`.
- **Change:** The webhook now records `charge.refunded`, `charge.dispute.created/closed/funds_withdrawn/funds_reinstated` into `stripe_financial_adjustments` with signed minor-unit gross (negative = funds out), idempotent per Stripe event (existing `StripeEvent` dedupe) and per source object (unique `(source_type, source_object_id)`), correlated to the rental by PaymentIntent. Fees, net and venue/JUICED deltas are left NULL until authoritative BalanceTransaction data is retrieved; they are never guessed. A dispute close advances `financial_state` to `dispute_won`/`dispute_lost` on the same row. A refund does not rewrite the rental's payment history. Events for unknown PaymentIntents are acknowledged (200) and recorded as `unmatched` receipts so Stripe does not retry forever. Added admin-only `GET /api/v1/admin/rentals/<built-in function id>/adjustments` and an `adjustments` summary (recorded gross only) in `/api/v1/admin/settlements`.
- **Tests:** Exact-head backend run `52853566814`: 167 passed (8 new). Covers signed refund recording, per-event and per-object idempotency, second partial refund, dispute created-then-closed state advance, dispute won, unmatched-PI acked-without-recording, settlements reflection, and admin-only access. Stripe fully mocked.
- **CI after merge:** integration head `7a63359cbf6c1a7fc92018483eb10b61cdb0968f`: backend and Android both green.
- **Remaining for #95 to be fully done:** retrieve actual Stripe fees for each adjustment (BalanceTransaction) and compute venue/JUICED deltas; subtract settled adjustments from reported net proceeds. That step needs the owner's Stripe test configuration, like the existing per-rental fee reconciliation.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change, because nothing new is in `main`. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — legacy-server PR triage (revision 107)

- **Task:** Resolve the two-servers question: for each of the 21 open PRs that target the legacy `backend/app.py` and its HTML pages, decide whether the FastAPI service already covers it, so nothing is duplicated and the owner knows what is genuinely missing.
- **Responsible area:** Release/deployment coordination; Backend & API; QA & security.
- **Status:** Analysis committed as `docs/LEGACY_PR_TRIAGE.md` on `main`. No code changed.
- **Findings:** Already covered in FastAPI (recommend closing): #41, #47, #58, #42, #84, #38, #39, #80, #70. Not applicable to the FastAPI/Android architecture (recommend closing): #65 (legacy kiosk.html; Android a11y is Issue #48), #64, #121 (SQLite backups; staging is PostgreSQL, operational Issue #51). Genuinely missing and portable: #78/#88 (customer privacy), #52/#82 (station inventory reconciliation sessions), #74/#75 (maintenance/support tickets), #53 (campaign timestamps), #59/#122 (OpenAPI conformance tests).
- **Security spot-check:** The FastAPI owner dashboard escapes every dynamic value with `esc()` (covers `& < > " '`), including inside single-quoted `data-*` attributes, before `innerHTML`; no unescaped sink remains, so the #42/#84 XSS concern is already addressed.
- **Recommended port order for the missing set:** customer privacy, then inventory reconciliation sessions, then maintenance/support, then (only if pursued) campaign normalization and OpenAPI conformance.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.


## Session record — route auth conformance guard; privacy/support/campaign ports found non-applicable (revision 108)

- **Task:** Port the remaining owner-independent legacy features from the triage.
- **Responsible area:** QA & security; Backend & API.
- **Status:** One guard merged into `integration/pricing-webhook-safe` (PR #129). The other "missing" legacy features were found not to be clean ports (below).
- **Done — auth conformance guard (#59/#122 for FastAPI):** `backend/tests/test_auth_conformance.py` introspects every route and asserts admin and station routes keep an auth dependency, with an explicit public allowlist (`rental-plans`, `health`, `ready`, `admin/dashboard`, both Stripe webhooks, the vendor callback) that is itself checked for staleness, plus a behavioral 401 check. Any future route under `/api/v1/admin/` or `/api/v1/device/` added without its auth dependency now fails CI. Exact-head backend run `52855694390`: 172 passed.
- **Finding — privacy (#78/#88), maintenance/support (#74/#75), campaigns (#53) do not port cleanly:** the legacy versions are built on `customers`, `payments`, `support_cases`, `audit_logs` and campaign tables that the FastAPI schema does not have. FastAPI kiosk rentals are anonymous card-present transactions with no stored customer PII (only Stripe references), so a customer privacy preview/anonymization keyed by `customer_ref` has nothing to act on, and support/campaign workflows need new data models. These require a product decision (does JUICED store any customer identifier? are kiosk ad campaigns in scope?) and were not built speculatively. Station inventory reconciliation sessions (#52/#82) are partly covered by `/api/v1/admin/inventory` and the hardware reconciliation queue; the session/audit workflow remains optional.
- **CI after merge:** integration head `39d419c9e4f67a0ed432ff7366fa7e27679f66c3`; backend and Android both green.
- **Physical testing required:** No. No serial access or writes, hardware dispatch, battery release, live Stripe charge, deployment, environment change, or deployed-database migration occurred. Physical battery testing remains NO-GO.
- **Progress impact:** No weighted area or overall change. Official overall remains 60.1% provisional; physical acceptance remains 0%.
