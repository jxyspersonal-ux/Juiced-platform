# JUICED Physical-Test Readiness Checkpoint

Checkpoint captured: 2026-12-28 (UTC)
Repository: https://github.com/jxyspersonal-ux/Juiced-platform
Purpose: durable handoff so future engineering sessions do not repeat completed work or mistake separate PRs for one integrated candidate.

## Safety decision

NOT READY for TS58 physical UART capture, physical reader transactions, battery dispense, or return testing.

Until explicit gates are met:
- No UART receive/open/capture. Reading consumes bytes and requires supplier approval independently verified with the supplier, confirmation the supplier service is stopped, and confirmation of the physical controller mapping.
- No serial writes, command dispatch, actuator control, battery release, or live Stripe charge.
- Keep hardware-release flags disabled.
- CI/emulator tests may continue. A CI pass does not authorize physical hardware operations.

## Current measured progress

- First controlled, non-destructive physical-test readiness: 49% engineering estimate.
- Battery dispense/return readiness: 30% engineering estimate.
- These are milestone estimates, not test pass rates. Do not increase them merely because multiple overlapping PRs pass.

## Confirmed recent CI evidence

- PR #2 / #3 shared driver branch, SHA 34fb6c1c68c25b23033315929dde8762fead6384: backend run 52215717022 SUCCESS; Android run 52215716980 SUCCESS. Count this implementation once, not twice.
- PR #105 supplier receive-capture authorization, SHA f33d80525f166307862a902a76893d96c41e5460: Android run 52215424960 SUCCESS. This is a separate branch from PR #2. The authorization change was also present on the PR #2 branch at checkpoint time; verify branch ancestry/diff before integrating or closing anything.
- PR #111 strict physical Stripe Reader M2 selection, SHA 208abeef79799c697bd8b7578bf004d2ecb91467: Android run 52215703750 SUCCESS. It closes the implementation scope of issue #109; check whether the issue has been closed/linked properly.
- PR #108 explicit API environment target, latest SHA 6dadd80f0063e7fa82c3e58365791842e1e8a0bb: Android run 52216653134 was IN_PROGRESS. Its workflow has passed byte-preservation policy and native ABI/APK build steps; protocol unit tests were running; artifact/provenance/emulator steps pending.
- PR #107 physical M2 discovery instrumentation, latest SHA 070fb96dbbdfaee15422e99135b7021f22b0b7d1: Android run 52216679171 was CANCELLED during protocol unit tests. Job 161472805863 was explicitly rerun successfully; inspect its new attempt before claiming completion.
- Issue #23 documentation branch backend tests passed (run 52215746278 on SHA 30274320f97a0a5fa19d9cd35b847f5346b83971), but this does not prove Render staging credentials or station provisioning work in the live environment.

## Branch / PR coordination

- PR #2 and PR #3 share the same driver source branch/commit. Treat as one implementation and review the differing base targets carefully.
- PR #105 contains supplier-approval authorization for receive capture. Its branch is based on the provenance branch; PR #2's driver branch also contains the gated receive transport. Compare actual current files and ancestry before merging to avoid losing the newer byte-preserving termios policy.
- PR #102 supplies APK provenance verification. PR #108 ports explicit API-target protections onto the provenance-enabled driver branch. Do not build or install a candidate until both safeguards are present on the same tested commit.
- PR #107 adds emulator instrumentation for the M2 initialization and payment gates. PR #111 implements strict M2-only selection. They complement each other; neither means a physical M2 test has occurred.
- PR #99/#100/#103 are the active station-bound Stripe Terminal security and regression-test slices related to issue #96. Do not duplicate the legacy backend implementation in PR #8.
- Issue #23 remains a real configuration verification item: payment-device token, station-bound credential, admin token, Stripe secret, webhook signing secret, and Terminal location ID must not be conflated.

## Next work, in order

1. Inspect the rerun attempt for PR #107 and the still-running PR #108 workflow. Read failed/cancelled step logs; do not claim stale SHA results validate new commits.
2. Review the combined driver branch for both supplier approval gating and strict byte-preserving termios policy. Ensure all UART entry points are gated and no tcsetattr, serial write, or actuator dispatch path is reachable.
3. Reconcile PR #2/#3/#105/#102/#108 branch ancestry and create one reviewable candidate branch without dropping any safety commits. No broad auto-merge.
4. Verify staging API URL is explicit HTTPS and station-bound credentials are provisioned/verified on the actual staging service. A typed token label or passing mock test is not proof.
5. Produce one candidate APK from the combined tested SHA; verify package/version, expected native ABI, signature, signer certificate hash, and APK SHA-256. Keep it sandbox/debug only.
6. Only after supplier approval is independently verified and supplier service is confirmed stopped, prepare a controlled read-only access check. Do not read UART bytes until physical mapping and service stop are confirmed.
7. Keep actual battery dispense/return blocked until the serial protocol is supported by supplier-approved captured evidence, exact framing/checksum/ACK behavior is verified, duplicate/lost-ACK recovery is proven, and an approved supervised hardware test plan exists.

## Known limits / handoff rules

- GitHub-visible branches, commits, PRs, issues, CI, and artifacts are the evidence source. Private workspaces of other agents are not visible; do not invent their identities or individual completion percentages.
- Count shared commits and stacked PRs once.
- Do not repeat passing tests unless a new commit changes the tested code, a run was cancelled, or evidence indicates the previous result is invalid.
- Never infer a TS58 protocol frame, checksum, port mapping, or command from synthetic unit-test fixtures.
- Update this checkpoint when a meaningful gate changes; keep it in this dedicated branch and do not merge it into production by default.
## Follow-up audit after checkpoint creation

- Durable checkpoint committed on branch docs/physical-test-readiness-checkpoint: 467d3878674638a8c33aad16ae275cdbd5ee07fa. It is intentionally separate from main and release branches.
- PR #2 / #3 advanced to SHA a722f3335e2cfc44b78e55dbaa8781d54c0e1f0c. The only new commit after 02fa053 adds negative tests rejecting a blank supplier approval reference and an unapproved /dev/ttyUSB0 path. This is a useful validation-only addition; new backend and Android workflows 52216956320 and 52216956331 are in progress/pending. Do not reuse earlier SHA test results as validation for a722f.
- PR #105 description was updated to state that its authorization transport and negative tests have been ported to the active driver branch. It explicitly says keep PR #105 draft and do not merge it separately; wait for the combined active-branch CI.
- PR #107 rerun was initiated for cancelled job 161472805863. GitHub now shows attempt 2 for run 52216679171 still in progress, and a later run 52216827133 on branch head 293a4287aced8521c3183581fd3884bc99a48db2 is pending. The current branch file contains the payment/battery-release safety notice. Check exact head SHA and latest attempt before interpreting results.
- PR #108 run 52216653134 remains in progress on SHA 6dadd80f0063e7fa82c3e58365791842e1e8a0bb; emulator smoke test had started. No completion claim yet.
- PR #2 and #3 still share the same branch. PR #3 remains a duplicate review target with a different base and is not mergeable; do not merge it separately.
- Source review on active driver branch confirms the UART button performs an authorization-gated open/close-only check, not receive capture. The dialog states opening may affect the driver and does not prove controller mapping. The native receive transport remains separate and requires Ts58ProbeAuthorization. This is not authorization to run it.
- MainActivity's diagnostic-only path inventories /dev entries without opening ports. Do not treat canRead/canWrite metadata as evidence of controller mapping.
- Do not count the checkpoint branch itself as product readiness or a physical-test gate passed.