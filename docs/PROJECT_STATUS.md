# JUICED Platform — Engineering Status

**Checkpoint:** 2026-12-28  
**Overall estimated completion:** 60%  
**Physical battery-dispense readiness:** NOT READY

This file is the durable engineering checkpoint. Percentages are engineering estimates, not CI metrics or a claim that open pull requests are completed. Re-check each PR head SHA and its matching workflow run before treating a result as current.

## Verified automated results

- **TS58 driver/emulator branch:** PR #3 commit `34fb6c1c68c25b23033315929dde8762fead6384` passed the Android kiosk build and backend test workflows. The branch has since advanced; current PR #3 head is `a722f3335e2cfc44b78e55dbaa8781d54c0e1f0c`, with current-head Android CI in progress and backend CI pending. PR #3 previously reported a dirty merge state against `main`; after the head advanced, GitHub's latest mergeability calculation was still unknown. PR #2 uses the same head branch with a different base. Re-check mergeability and resolve the stacked-branch relationship before merging either.
- **Supplier-approval receive-capture gate:** PR #105 head `f33d80525f166307862a902a76893d96c41e5460` passed Android CI, including fail-closed UART byte-preservation tests, TS58 ABI/build checks, protocol unit tests, APK signature/provenance generation, and emulator smoke tests.
- **Physical Stripe Reader M2 selection:** PR #111 head `208abeef79799c697bd8b7578bf004d2ecb91467` passed Android CI. Physical discovery now filters for the `STRIPE_M2` device type rather than accepting any non-simulated reader.
- **M2 discovery UI safety tests:** PR #107's previous head failed one instrumentation assertion because the test checked a static warning after the transient status message changed. The assertion order was corrected in commit `293a4287aced8521c3183581fd3884bc99a48db2`; its matching Android CI run is pending. Do not call this pass until that exact SHA completes successfully.
- **Explicit TS58 API target:** PR #108 head `6dadd80f0063e7fa82c3e58365791842e1e8a0bb` is undergoing Android CI. An earlier failure belonged to an older SHA and is not the current result.
- **Station-bound Terminal integration:** PRs #99 and #103 contain active FastAPI station-binding and combined regression-test work. PR #100 overlaps part of #103 and has a stale pre-station-DID metadata assertion; reconcile the overlap and update expectations before merging both.

Cancelled workflow runs caused by newer commits are not test failures. A successful run on an older SHA does not validate a newer PR head.

## Workstream estimates

| Workstream | Estimate | Remaining gates |
|---|---:|---|
| Android software and CI | 92% | Current-head CI, M2 UI gate, final APK/provenance review |
| Backend and API | 85% | Reconcile station-bound Terminal implementation and final regression suite |
| Stripe and station security | 70% | Verify station credential, test Location, webhook secret, and real M2 test-mode connection |
| Staging configuration | 45% | Confirm HTTPS API target and station-specific staging credential without committing secrets |
| TS58 hardware protocol | 20% | Supplier-approved access, verified port, response framing/checksum, acknowledgements and recovery |
| Physical acceptance testing | 0% | No physical dispense/return acceptance test completed |

The overall estimate remains **60%** because the remaining work is dominated by hardware protocol validation, staging credentials, and physical acceptance tests. Passing CI does not substitute for those gates.

## Physical-test safety decision

**Not ready for physical battery dispensing or return.**

Allowed before physical acceptance:
- Android emulator and automated backend tests.
- Stripe test-mode software validation using mocked or simulated readers.
- Local read-only diagnostics that do not open serial ports.
- Review of source, protocol evidence, CI artifacts, and APK provenance.

Still prohibited:
- Serial writes or guessed protocol frames/checksums.
- Physical battery release or return commands.
- Live Stripe charges.
- Production deployment or enabling hardware release.

## Blocking gates, in order

1. Complete current-head CI for PR #107 and PR #108; verify run SHA equals PR head SHA.
2. Reconcile the station-bound Terminal changes and overlapping tests in PRs #99, #100, and #103. Keep the server authoritative for station identity, rental ownership, amount, currency, and PaymentIntent metadata.
3. Verify staging configuration: explicit HTTPS API base URL, station-specific bearer credential, Stripe test secret, test Terminal Location, and test webhook signing secret. Never put credentials in Git.
4. Obtain the supplier's written approval for the exact UART port and confirmation that the supplier controller service can be stopped safely.
5. Only after that approval, perform the explicitly gated read-only port-access check. Do not send bytes or alter UART settings.
6. Capture and independently verify actual controller response framing, checksum, command acknowledgement, error response, and timeout/recovery behavior from trustworthy supplier evidence or approved observation. Do not infer missing protocol details.
7. Keep hardware dispatch disabled until a reviewed, testable driver can prove idempotent command recovery and safe handling of lost acknowledgements.
8. Run a controlled Stripe test-mode M2 payment, then a separate supervised dispense/return acceptance test only after all prior gates pass.

## Continuity and coordination

- Treat GitHub branches, commits, issues, PRs, and workflow runs as the shared auditable project record.
- Check the exact current PR head before every test-status claim; do not duplicate tasks already represented by open PRs/issues.
- Several PRs are stacked. Open PR count is not a completion count. Review base/head relationships and overlapping file changes before merging.
- GitHub currently exposes work under the linked account; it does not expose private workspaces or private task state for other AI agents. Do not claim visibility into those private tasks.
- Preserve safety constraints above when continuing work. This checkpoint should be updated when a milestone is verified, not merely when a PR is opened.
