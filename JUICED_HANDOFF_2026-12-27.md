# JUICED Project Continuity Handoff
Date: 2026-12-27
Repository: https://github.com/jxyspersonal-ux/Juiced-platform
Default branch: main
Checkpoint branch: backup/handoff-2026-12-27

## Purpose
This file preserves the current engineering state, decisions, constraints, and next actions so work can resume without relying on chat history.

## Latest reported change
The user reports a read-only UART reporting correction in commit `20ef105`: a full receive buffer is now reported as `mayHaveMoreData`, not as definitely truncated. This is semantically correct because a full buffer only indicates that additional bytes may remain unread; it does not prove truncation. The user reports that the updated Android workflow has been queued.
Verification caveat: the GitHub repository search available during this checkpoint did not return commit `20ef105` or a `mayHaveMoreData` match. Do not claim this commit or its CI results are verified until the commit is located in the repository and the workflow run is inspected.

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
1. Locate and verify reported commit `20ef105` in the intended repository/branch.
2. Inspect the queued Android workflow: build, protocol/unit tests, instrumentation/JUnit reports, emulator smoke test, and APK artifact. Record exact run IDs, outcomes, failing test names, and artifact identifiers.
3. Validate the receive-only TS58 capture and replay path using supplier-approved raw byte captures.
4. Preserve raw bytes, timestamps, capture metadata, fixture provenance, and integrity hashes; replay immutable fixtures through the decoder and validate deterministically.
5. Keep inbound framing, response boundaries, and checksum rules marked UNVERIFIED until grounded in supplier-approved captures or authoritative protocol documentation.
6. Continue backend/API, Android kiosk, dashboard/kiosk UI, and Stripe sandbox validation without enabling live operations.
7. Resolve secure station-bound credential provisioning (station bearer token and device identifier) through the approved provisioning flow; never commit credentials.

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
- Fetch repository branches and locate `20ef105`; confirm whether it belongs to this repository and whether it is reachable from the current branch.
- Inspect the workflow run triggered by that commit and capture exact build/test/emulator outcomes.
- If the commit cannot be found, ask for the correct repository/branch or commit URL rather than guessing.
- Review the receive-only capture/replay implementation and tests; keep protocol decoding conservative until approved raw fixtures are available.
- Update this handoff after each material milestone, preserving earlier checkpoints rather than silently overwriting evidence.

## Recovery principle
The Git repository is the source of truth for code and commit history. This handoff is a continuity index, not a substitute for Git history, CI logs, release artifacts, or raw supplier captures. Keep a second independent copy of important release artifacts and approved raw fixtures in an access-controlled backup location when available.
