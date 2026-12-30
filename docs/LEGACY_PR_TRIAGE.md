# Legacy-server PR triage (vs. the FastAPI service)

`main` still contains the original standalone server (`backend/app.py`, `backend/dashboard.html`,
`backend/kiosk.html`, SQLite). All active development is on the FastAPI service under
`backend/app/`, carried on `integration/pricing-webhook-safe`. 21 open PRs change only the
legacy files, so merging them would not improve the FastAPI service. This triage records,
for each, whether FastAPI already covers it, so no work is duplicated (per the project's
"do not duplicate work" rule). Verified against integration head as of status revision 107.

## Already covered in FastAPI — recommend closing

| Legacy PR | Feature | How FastAPI already covers it |
|---|---|---|
| #41 | Readiness vs. liveness | `GET /health` (liveness) and `GET /ready` (read-only DB readiness, never migrates) |
| #47 | Admin auth on rental detail | Rental reads are station-scoped; every `/api/v1/admin/*` route depends on `require_admin` |
| #58 | HTTP security headers + CSP | `@app.middleware("http")` sets `X-Content-Type-Options`, `X-Frame-Options: DENY`, and a CSP with `frame-ancestors 'none'`, `base-uri 'none'` |
| #42, #84 | Dashboard unsafe HTML rendering | The FastAPI dashboard routes every dynamic value through `esc()` (escapes `& < > " '`), including inside `data-*='...'` attributes, before `innerHTML`. No unescaped sink remains |
| #38 | Revenue inflated by join fan-out | `/api/v1/admin/settlements` sums per rental over a single `Rental→Machine` join; there is no bank/battery join to fan out |
| #39 | Consistent report date-range semantics | `/api/v1/admin/settlements` validates ISO-8601 `start`/`end`, requires both-or-neither and a timezone, and uses one `>= start, < end` window everywhere |
| #80 | USD-only pricing/aggregates | The catalog and every rental are `usd`; settlement and adjustment reports are USD |
| #70 | Ambiguous HTTP framing / unbounded bodies | Served by uvicorn/ASGI (not the legacy WSGI parser); the one raw-body endpoint, the vendor callback, bounds the body to 16 KB |

## Not applicable to the FastAPI / Android architecture — recommend closing

| Legacy PR | Why it does not port |
|---|---|
| #65 | Kiosk accessibility targets the legacy `kiosk.html`. The FastAPI customer kiosk is the Android app (`CustomerKioskActivity`); its accessibility is Issue #48, separate work |
| #64, #121 | SQLite online-backup/restore. Staging/production is PostgreSQL; backups are an operational, host-side task (Issue #51) that needs the owner's chosen host and schedule, not a code port |

## Genuinely missing in FastAPI — candidates to port (owner-independent code)

| Legacy PR | Feature | Launch relevance |
|---|---|---|
| #78, #88 | Customer privacy preview; block privacy actions on paid-but-undispensed rentals; data-retention policy | Compliance-relevant for a first public launch. Highest priority of the missing set |
| #74, #75 | Maintenance and support ticket workflows + dashboard actions | Useful operationally; not required for a single first machine |
| #52, #82 | Auditable station inventory reconciliation sessions | Partially covered by `/api/v1/admin/inventory` and the hardware reconciliation queue; the session/audit workflow is not yet ported |
| #53 | Campaign schedule timestamp normalization | Only if kiosk ad campaigns (Issue #49) are in scope; not required for a first launch |
| #59, #122 | OpenAPI route/auth conformance tests | FastAPI auto-generates its OpenAPI; a conformance test could be added against it, but the legacy `openapi.yaml` contract does not apply |

## Recommended order for the missing set
1. Customer privacy (#78/#88) — compliance.
2. Station inventory reconciliation sessions (#52/#82) — extends existing inventory.
3. Maintenance/support tickets (#74/#75) — operational.
4. Campaign normalization (#53) and OpenAPI conformance (#59/#122) — only if those areas are pursued.

The legacy PRs themselves should be closed rather than merged; this file records why, so the
decision is auditable.
