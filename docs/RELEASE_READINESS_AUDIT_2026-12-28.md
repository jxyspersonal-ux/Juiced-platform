# JUICED Release and Deployment Readiness Audit

**Audit date:** 2026-12-28 UTC  
**Repository:** `jxyspersonal-ux/Juiced-platform`  
**Canonical status snapshot:** revision 081, last recorded 2026-12-28 04:04:10 UTC  
**Main branch snapshot:** `2a79316e3740deab09568dfcd44e8ceba3b16398`  
**Official project completion:** 60.1% provisional weighted estimate, unchanged by this audit.

## Executive decision

**NO-GO for production release. NO-GO for a unified staging acceptance claim.**

The repository and connected Render workspace show multiple JUICED backend deployments and divergent Git branches. The service named `juiced-stripe-staging` is a legacy SQLite-backed HTTP server, not the newer FastAPI application. The FastAPI service is `juiced-api-5pii`, but it is deployed from an older commit on a non-main branch and its direct environment-variable names do not match several names read by the FastAPI code. A separate worker is deployed from the same older branch snapshot.

There is no verified evidence that the Android kiosk, FastAPI service, intended staging database, station credential, Stripe Terminal reader, webhook, dashboard, and backup process have completed one integrated staging test. Passing isolated CI checks are useful component evidence, not an end-to-end release acceptance.

No deployment, configuration change, database mutation, credential rotation, live charge, serial write, or hardware release was performed during this audit.

## 1. Repository and PR state

At the audit snapshot, main was `2a79316e3740deab09568dfcd44e8ceba3b16398`. The canonical status file was revision 081 and retained the 60.1% provisional weighted estimate.

The main tree contains the legacy `backend/app.py`; the FastAPI package `backend/app/main.py` is present on the separate `work/ts58-independent-hardware-probe` integration line, not on the audited main snapshot. This means the code deployed by the FastAPI service is not yet established as the canonical merged application.

Relevant open, draft PR dependency chain:

| PR | Head SHA | Base branch / base SHA | Release relevance |
|---|---|---|---|
| #8 | `892a504469dbc66f6d147c37691caac14cf07748` | `test/payment-webhook-recovery` / `0227881722babdcce732c923fcb24a7095d916ed` | Legacy staging HTTP service |
| #9 | `3ea5c4ff996aea0a0c2de475abc335e2d81e7f71` | `work/ts58-independent-hardware-probe` / `d842c8647d0e841d13663e971e597c0cc42690a5` | FastAPI/TS58 integration base |
| #10 | `3f0d3ccb3f06cad3c8462e38ebfb890e654e7ae8` | PR #9 branch | Staging DB/Docker guidance |
| #11 | `612e0581e04ba542af37e656c7f877671c1356cf` | PR #9 branch | Centralized pricing |
| #13 | `50af3b84bda224a9f2a83f879bf35660206f8e05` | PR #9 branch | FastAPI pricing, Android, migrations |
| #94 | `7c66fa5cf94de2fbe155b62589ddfdf73eeabf3b` | PR #13 branch | Explicit Android API target |
| #99 | `55199c02cecbbe170067d39deaa3d3d49386acf7` | PR #13 branch | Station-bound FastAPI/Stripe |
| #103 | `498ecef36d42d992c05ecb46eb3c9e491799579d` | PR #99 branch | Combined station/Terminal tests |
| #114 | `821bc8190ba2cc186c2d9d1368d07a18dc4eb8b9` | `work/ts58-independent-hardware-probe` / `8d0dbaaabd6f5d46bdfc108cd4037db813fe5204` | FastAPI readiness probes |
| #17 | `f5885918c818c0040a08ff01cccce687f726d873` | main at older base `d1b27b6282a48a8a61529123668ba242dd2b6165` | Signed APK/provenance |
| #87 | `0101b23a9a3664c446d2ca7a70e1429d3ca1b4ad` | main at older base `d1b27b6282a48a8a61529123668ba242dd2b6165` | Credential variable contract |
| #64 | `c3977dbebc2c103d11869982af772ca96dd4dd1c` | main at older base `d1b27b6282a48a8a61529123668ba242dd2b6165` | SQLite backup/restore |
| #121 | `f4d898a066e2d27362c9a69598ed06ccfe2bb16a` | PR #64 at older base `f9bf3dd7b3284dce6f4f0859e3ab70e949dd76d3` | Restore no-clobber child |

These PRs are open/draft, not merged release artifacts. The base references above predate the audited main snapshot or are deliberately stacked on other open branches. Rebase and merge order must be reconciled before a release candidate is cut. In particular, do not merge PR #103 before #99, and do not merge #99/#94 before their intended FastAPI integration base (#13/#9 and the hardware-probe foundation) is reviewed. PR #8 is a separate legacy backend line and must not be mistaken for the FastAPI integration line.

## 2. Render deployment topology — read-only inspection

The connected Render workspace contains three services and one PostgreSQL instance. No cron job appeared in the service inventory. Environment-variable inspection returned key names only; values and secrets were not retrieved. Linked environment-group variables are not included in the key listing, so absence from a service's direct key list is not proof that no group supplies the value.

### `juiced-stripe-staging`

- Service: `srv-dcoo2p56e07s73be4shg`; URL: `https://juiced-stripe-staging.onrender.com`.
- Branch: `feature/stripe-terminal-sandbox`; configured Root Directory `backend/`, Dockerfile `Dockerfile`, context `.`, health path `/health`, port 10000.
- Current live deployment commit: `892a504469dbc66f6d147c37691caac14cf07748`.
- Dockerfile starts `python app.py`; that branch's `backend/app.py` is the legacy standard-library HTTP server. It stores SQLite at `JUICED_DB` or defaults to a local `juiced.sqlite3` file.
- Direct service keys include `JUICED_ADMIN_TOKEN`, `JUICED_PAYMENT_DEVICE_TOKEN`, `JUICED_STRIPE_SECRET_KEY`, `JUICED_STRIPE_TERMINAL_LOCATION_ID`, and `JUICED_STRIPE_WEBHOOK_SECRET`. Values were not read.
- Direct service keys do not include `DATABASE_URL`. No persistent disk was shown in the service configuration inspected. Treat local SQLite persistence across deploys/restarts as unproven and unsafe for authoritative rentals/payments.
- Auto-deploy is off. The service is live, but it is not the FastAPI application described by the newer station-bound integration PRs.

### `juiced-api-5pii` — FastAPI service

- Service: `srv-dcoasb4ipgvc73eschag`; URL: `https://juiced-api-5pii.onrender.com`.
- Branch: `work/ts58-independent-hardware-probe`; Root Directory empty; Dockerfile `./backend/Dockerfile`; health path `/health`; port 8000.
- Render's latest inspected live deployment was commit `ee121d19b819c2352d4afaf14801af503cf6edc1`. The configured Git branch head was `bf53a11a48f09c5e5ddc5318f8232e5221ecef58`; the running deploy is therefore behind its branch head.
- Direct service keys include `DATABASE_URL`, `JUICED_ADMIN_TOKEN`, `JUICED_ALLOW_LEGACY_DEVICE_TOKEN`, `JUICED_LOCAL_HARDWARE_ENABLED`, `JUICED_PAYMENT_DEVICE_TOKEN`, and `JUICED_STRIPE_TERMINAL_LOCATION_ID`, plus vendor flags/tokens. Values were not read.
- The FastAPI code inspected reads `STRIPE_SECRET_KEY`, `STRIPE_TERMINAL_LOCATION_ID`, and `STRIPE_WEBHOOK_SECRET`. Those exact names were not in the direct service key list. The listed `JUICED_STRIPE_TERMINAL_LOCATION_ID` is a different name. Verify linked environment groups and set the exact reviewed contract on the FastAPI service before any test transaction.
- FastAPI `require_device` authenticates a token by SHA-256 hash against an active `device_credentials` row and derives station identity from the associated machine. `JUICED_PAYMENT_DEVICE_TOKEN` is not automatically equivalent to that station credential. The optional legacy fallback reads `JUICED_DEVICE_TOKEN` and returns no station identity; it cannot satisfy station-only endpoints. Do not alias the variables or enable legacy auth as a shortcut.
- The API startup currently calls `Base.metadata.create_all(bind=engine)`. This is not a safe schema-upgrade mechanism for existing production-like databases. A reviewed migration runner/preflight is required.

### `juiced-worker-5pii`

- Service: `srv-dcoasb4ipgvc73eschbg`; branch `work/ts58-independent-hardware-probe`; command `python -m app.worker`.
- Latest inspected live deploy was also `ee121d19b819c2352d4afaf14801af503cf6edc1`, behind the current branch head.
- It has a direct `DATABASE_URL` key, but no separate scheduler/backup cron service was present in the workspace inventory.

### Render PostgreSQL

- Instance: `juiced-postgres-5pii`, ID `dpg-dcoarrkipgvc73esb4eg-a`, status available, Ohio, PostgreSQL 18, 15 GB, basic 256 MB plan.
- Its IP allowlist was `0.0.0.0/0`. Restrict database network access to the required services/trusted operators before production.
- A read-only metadata query found seven public tables: `batteries`, `device_commands`, `device_credentials`, `device_events`, `machines`, `rentals`, and `stripe_events`.
- No `schema_migrations`, `alembic_version`, or `customer_rental_requests` table was found.
- The FastAPI service has a `DATABASE_URL` key, but its value is hidden and the audit did not establish that it points to this specific database. Do not assume database ownership or environment based on its name.

## 3. Database and migration risks

1. The staging deployment named `juiced-stripe-staging` is SQLite-backed and has no direct `DATABASE_URL` key. Persistent disk configuration was not evidenced.
2. The FastAPI service has a `DATABASE_URL` key, but the live deploy is stale and the actual target database cannot be confirmed from the redacted configuration.
3. The inspected Render PostgreSQL schema has no migration-version table and no `customer_rental_requests` table.
4. The migration history on divergent branches is not a single safe sequence. The FastAPI hardware-probe branch contains `0007_machine_hardware_identity.sql`; the PR #13 integration branch contains `0007_customer_rental_requests.sql`. Both use version 0007 for different changes. Reconcile/renumber the migration graph before applying to any shared database.
5. The hardware-probe branch migration directory begins at 0002 and has no checked-in 0001 baseline. The staging readiness notes explicitly warn that the existing schema cannot be treated as a safe bootstrap target.
6. `Base.metadata.create_all()` can create absent tables but does not safely evolve existing columns, constraints, indexes, or foreign keys. Do not use it as a substitute for versioned migrations.

**Acceptance before staging schema changes:** identify a dedicated staging database and prove its ownership; capture a verified backup; add a reviewed baseline and migration-version tracking; resolve the 0007 collision; preflight existing schema columns/types/nullability/indexes/constraints/foreign keys; apply reviewed migrations only to a disposable/staging target; verify readiness and restore.

## 4. Authentication and Stripe configuration

### Station identity

- Android's API client sends a runtime bearer token and calls `GET /api/v1/device/identity` before using station functions.
- The FastAPI server expects a station-bound credential whose hash exists in `device_credentials`, with an active machine record and station DID.
- The Render API service lists `JUICED_PAYMENT_DEVICE_TOKEN`, but the inspected server does not treat that variable as the station-bound credential. The optional legacy fallback uses a different name and does not grant station identity.
- No evidence in this audit proves a credential has been provisioned to the actual TS58 and verified against the intended API URL.

**Acceptance:** register the intended machine/station DID, provision a station-bound credential through the reviewed admin provisioning flow, keep only its hash server-side, store the raw credential only in the approved kiosk secure storage, and verify the identity endpoint returns the expected machine ID/DID. Never place tokens in kiosk HTML, logs, source, GitHub comments, or this report.

### Stripe Terminal and webhooks

- The FastAPI branch reads `STRIPE_SECRET_KEY`, requires a test secret beginning `sk_test_` for its Terminal connection-token route, reads `STRIPE_TERMINAL_LOCATION_ID`, and validates webhook signatures using `STRIPE_WEBHOOK_SECRET`.
- The FastAPI Render service's direct key list does not show those exact names; its visible Terminal key is `JUICED_STRIPE_TERMINAL_LOCATION_ID`. The legacy staging service has `JUICED_STRIPE_SECRET_KEY`, `JUICED_STRIPE_TERMINAL_LOCATION_ID`, and `JUICED_STRIPE_WEBHOOK_SECRET`, but it is not the FastAPI service.
- Because environment groups are excluded from the key listing, verify whether an approved group supplies the exact FastAPI names. Do not print values or copy secrets between services.
- No evidence was found of a successful test-mode reader transaction and signed webhook completing against the same deployed FastAPI service and intended staging database.

**Acceptance:** configure the exact test-mode secret, Terminal location, and webhook signing-secret names on the selected FastAPI staging service (or a reviewed environment group); verify the endpoint uses raw webhook request bytes and signature validation; confirm test-mode account/reader/location association; execute one controlled test transaction and verify durable rental/payment correlation. No live charges.

## 5. CI and artifact evidence

The following exact-head checks were found successful for the listed PR commits:

| PR | Exact head | Successful check evidence | What it does not prove |
|---|---|---|---|
| #13 | `50af3b84bda224a9f2a83f879bf35660206f8e05` | Build `52200226684`; test `52200226763` | Merged main, live staging, DB migration, TS58 acceptance |
| #94 | `7c66fa5cf94de2fbe155b62589ddfdf73eeabf3b` | Build `52202575463` | Correct deployed API target or credential provisioning |
| #99 | `55199c02cecbbe170067d39deaa3d3d49386acf7` | Test `52210752545` | Real reader, live station identity, webhook, merged deployment |
| #103 | `498ecef36d42d992c05ecb46eb3c9e491799579d` | Test `52212147524` | Physical dispense/return or full staging acceptance |
| #17 | `f5885918c818c0040a08ff01cccce687f726d873` | Build `52201843832` | Production signing, managed kiosk profile, installation |
| #64 | `c3977dbebc2c103d11869982af772ca96dd4dd1c` | Backup/restore runs `52221358356`, `52221349309` | Host scheduler, alert delivery, production restore |
| #121 | `f4d898a066e2d27362c9a69598ed06ccfe2bb16a` | No exact-head run found in the inspected Actions results | No-clobber fix is not yet CI-verified on its current head |

All listed PRs remain open/draft at the inspected snapshot. CI results validate the exact commit and test scope only; they do not establish deployment or cross-system operation.

## 6. Release gate checklist

| Gate | Status | Evidence required to pass |
|---|---|---|
| One canonical FastAPI release branch/service | **BLOCKED** | FastAPI application merged/rebased on the approved release base; exactly one selected staging API service deployed from the recorded SHA |
| Staging database identity and persistence | **BLOCKED** | Dedicated staging DB ownership confirmed; API `DATABASE_URL` target confirmed without disclosing value; persistent storage strategy documented |
| Migration safety | **BLOCKED** | Baseline/version table; 0007 conflict resolved; preflight and upgrade tests on disposable copy; verified backup/restore |
| Station-bound credential | **BLOCKED** | Approved station credential provisioned and identity endpoint returns expected machine/DID; legacy shared token not used for station routes |
| Stripe Terminal test mode | **BLOCKED** | Correct test secret, location, webhook signing secret and reader association configured on FastAPI service; signed webhook test passes |
| Android API target and artifact provenance | **IN PROGRESS** | Final APK points to selected staging URL; signed artifact hash/provenance verified; installed on TS58 under approved kiosk profile |
| Unified checkout-to-webhook-to-dashboard test | **NOT STARTED as a release acceptance** | Test-mode flow passes from catalog/quote through idempotent rental, Terminal payment, webhook, durable DB state and dashboard reporting |
| Backup scheduling, alerts and restore rehearsal | **BLOCKED** | Render Cron Job or approved external scheduler installed; retention/access policy; failure alert delivered in test; synthetic rental/payment-reference/inventory/audit records survive restore |
| Monitoring, rollback and incident response | **BLOCKED** | Readiness/health checks, alert routing, artifact rollback procedure, backup recovery and operator runbook tested |
| Hardware safety/physical acceptance | **NO-GO** | All hardware protocol and interlock gates independently verified, then explicit owner approval and supervised physical acceptance. No dispatch before then |
| Production deployment | **NO-GO** | All above applicable gates passed, change reviewed/approved, rollback and monitoring proven; explicit release authorization |

## 7. Prioritized blocker register

| Priority | Owner role | Blocker | Verifiable acceptance criterion |
|---|---|---|---|
| P0 | Backend lead + Render administrator | Two backend services are not one coherent staging target; the named staging service is legacy, while FastAPI runs separately from a non-main branch and stale deployed SHA | Select and document one FastAPI staging service, branch, commit SHA, Docker context, health/readiness paths and base URL; deploy only after review |
| P0 | Backend/database lead + Render administrator | Database target, ownership, migration baseline and migration sequence are not proven; 0007 migration collision exists | Dedicated staging DB confirmed; target identity checked; version table/baseline and unique ordered migrations pass preflight/upgrade/restore tests |
| P0 | Backend/security lead | No verified station-bound credential for the actual TS58; existing payment-device variable is not the station credential | Provision and securely install station-bound credential; identity endpoint returns expected machine ID and station DID; no credential in logs/browser storage |
| P0 | Payments lead + Render administrator | FastAPI Stripe variable names are not aligned with visible direct service keys; no integrated signed-webhook evidence | Exact test secret/location/webhook keys verified on FastAPI service or approved env group; test reader transaction and webhook pass |
| P1 | Android lead | Final kiosk artifact has not been proven against the selected deployed FastAPI target | Build/sign APK from approved commit, verify SHA/provenance, install on TS58, verify identity/catalog/checkout screens |
| P1 | QA/integration lead | Isolated CI does not prove the full checkout/payment/webhook/dashboard chain | One automated staging test suite against disposable/staging resources plus controlled test-mode reader evidence; no battery dispense |
| P1 | Operations lead | No Render cron job or verified backup schedule/alert/restore rehearsal is present | Configure Render Cron Job or approved external scheduler; demonstrate scheduled backup, failure alert, and synthetic-data restore |
| P1 | Release manager | Rollback and unified release runbook are not evidenced | Record known-good artifact/deploy SHA, rollback action and database recovery constraints; rehearse in staging |
| P2 | Security lead | PostgreSQL allowlist is open to `0.0.0.0/0`; broader security controls remain | Restrict database access, validate TLS/access policy, rate limits, CSP, least privilege, and security monitoring |
| P2 | Hardware lead + owner | Physical controller protocol and dispense/return acceptance remain gated | Keep hardware dispatch disabled; only begin supervised physical acceptance after protocol evidence and explicit approval |

## 8. Recommended dependency and merge order

1. **Freeze production changes.** Keep hardware dispatch disabled and do not use production credentials or databases for tests.
2. **Choose the canonical runtime.** Decide whether the legacy `juiced-stripe-staging` service will be retired or retained only as a clearly labeled legacy/demo service. It is not the FastAPI staging target.
3. **Reconcile the FastAPI base.** Rebase/review `work/ts58-independent-hardware-probe` and PR #114 against current main. Then reconcile PR #9 on that base.
4. **Resolve migrations before deploying the integration stack.** Merge/rebase PR #13 and PR #99 only after the migration graph is made unique and the schema baseline is safe. Resolve the competing 0007 migrations before any shared DB upgrade.
5. **Integrate Android configuration and payment logic.** Review PR #94 and PR #99 against the same selected API contract. Merge PR #103 after PR #99. Keep PR #8 separate unless there is an explicit decision to replace the legacy service.
6. **Reconcile operational documentation and release artifact work.** Update PR #87 to the exact station/payment variable contract; rebase PR #17 onto the approved release base and verify signed artifact provenance.
7. **Finish backup operations.** Reconcile PR #64 and child PR #121; run exact-head CI on #121; configure a Render Cron Job or approved external scheduler; prove failure alert and synthetic restore.
8. **Run staging-only end-to-end acceptance.** Verify station identity, catalog pricing, idempotent rental creation, test-mode Terminal connection, payment intent, signed webhook, durable state, dashboard reporting and recovery. Do not trigger physical battery release.
9. **Complete release review.** Confirm monitoring, access controls, rollback, backups, operator runbooks, and artifact provenance. Only then request explicit production-release authorization.

## 9. Audit limitations and safety

- Render environment inspection returned key names only; secret values were not retrieved. Environment-group keys are not included in the service-level key list.
- The FastAPI service's `DATABASE_URL` value was not inspected, so the audit does not claim that it points to the listed PostgreSQL instance.
- The Render database was queried only for schema metadata; no application records were read or changed.
- No deploy, environment update, service restart, migration, backup/restore against a live DB, live Stripe charge, credential rotation, serial command, hardware dispatch, or battery release was performed.
- The official 60.1% weighted completion estimate is not recalculated by this audit. No completion credit is awarded for this report or for open PRs.
