# JUICED Backend MVP (local)

A runnable, dependency-free Python backend proving the first rental lifecycle steps. It uses SQLite locally and deliberately does **not** connect to Coolink or control kiosk hardware.

## Run
```bash
python3 seed_demo.py
python3 app.py
```
API listens on `http://127.0.0.1:8080`.

## Test
```bash
python3 -m unittest discover -s tests -v
```

## Demo flow
1. `POST /api/v1/rentals/quote` with `{"machine_id":"<id from local DB>","duration_minutes":30}`.
2. `POST /api/v1/rentals` with quote ID/customer ref and `Idempotency-Key` header.
3. For local testing only, send a signed `payment.succeeded` event to `/api/v1/payments/webhooks/dev`. Signature is HMAC-SHA256 over compact, key-sorted JSON using `JUICED_DEV_WEBHOOK_SECRET`.
4. `GET /api/v1/rentals/{rental_id}` returns `paid`.

The dev webhook is not a Stripe integration and must never be exposed publicly. Real Stripe Terminal intent creation/webhook verification remains unimplemented and requires server-side Stripe credentials and the approved Terminal flow. Hardware release and return confirmation remain disabled; payment alone never marks a rental active.

## Scope and safety
- No Coolink endpoints, credentials, SDKs, or data connections.
- No machine release command.
- No real card data or Stripe secrets stored.
- `hardware_enabled` is hard-coded false.

## Owner dashboard
Start the API and open `http://127.0.0.1:8080/`. The dashboard refreshes every 15 seconds and reads the read-only admin overview and recent-rentals endpoints. It is a development console, not a secured public admin portal.

## Hardware boundary
`hardware_adapter.py` defines the only intended interface for machine control. Its default implementation rejects release and return commands. See `HARDWARE_INTEGRATION_GATE.md` for the evidence required before any real controller implementation.

## Customer kiosk preview and multiple pricing
- Open `http://127.0.0.1:8080/kiosk?machine=JUICED-DEMO-01` for the landscape customer-facing kiosk preview.
- The demo seed creates draft prices: 30 minutes $6, 1 hour $9, 2 hours $15, and 24 hours $25. The 30-minute $6 tier preserves the previously selected JUICED price; the longer tiers are initial test suggestions and should be validated against venue demand and charger replacement costs.
- Pricing is read from the database. `GET /api/v1/machines/{machine_code}/pricing` returns active options. Local development `POST /api/v1/admin/pricing` creates or updates a duration price using `machine_code`, `duration_minutes`, `amount_minor`, and optional `currency` / `active`.
- The kiosk obtains a server quote when a customer selects a duration. It deliberately does not create a rental or take payment while real Stripe Terminal checkout is unavailable.
- These admin endpoints have no authentication and are for localhost development only. Do not expose this server to the internet.

## Timed power-bank cutoff feasibility
A normal portable charger does not become remotely controllable because the rental backend has a timer. Actual timed cutoff requires a purpose-built smart bank whose MCU controls a correctly rated output power path and stores a local expiry deadline. Local enforcement is necessary so the bank still shuts off if it loses network/Bluetooth. Read `SMART_POWER_BANK_SPEC.md` for the design and bench-test gate. No existing bank is assumed to support this until its exact model and protocol are verified.

## New owner pricing editor

The owner dashboard (`/`) now includes a rental pricing editor. Select a machine, enter a duration in minutes and a USD amount, then save. Pricing is stored in `pricing_rules`; new quotes read the active rule. Existing quotes retain their quoted amount. The editor is currently local-development only and has no administrator authentication.

## Smart-bank authorization reference model

`smart_bank.py` models signed, bank-specific rental grants and local expiry enforcement. It intentionally only returns an allow/deny decision; it does not control electrical hardware. Its tests cover valid authorization, expiry, tampering, bank binding, missing grants, untrusted clocks, and weak keys. This is not a production firmware implementation or proof that the current power banks can be disabled.

Run all checks:

```bash
python3 -m unittest discover -s tests -v
```

The current test suite contains 14 tests.


## Rental expiry state machine (new)
`rental_lifecycle.py` defines the required evidence-based timing flow. The rental clock starts only after a matching bank is physically confirmed dispensed. At the deadline, status becomes `expired_pending_cutoff`; JUICED only records `expired` after the same bank and rental send a verified output-disabled confirmation. A matching dock confirmation records return. This is a pure software reference model and is not wired to a real bank, dock, or public endpoint. The model tests reject missing dispense confirmation, wrong bank IDs, false cutoff acknowledgements, and unconfirmed returns.


## Portable-bank inventory (new)
- `GET /api/v1/admin/banks` lists registered bank records and their latest reported telemetry.
- `POST /api/v1/admin/banks/register` registers/updates a serial, model, optional machine code, and optional slot number.
- `POST /api/v1/admin/banks/heartbeat` records a development battery percentage and firmware label for a registered serial.
- These endpoints are development scaffolding only. Heartbeat identity is **not authenticated**, so it must not be exposed to the internet or treated as trustworthy hardware telemetry. No physical power-bank command is sent or accepted.
- The owner dashboard now includes the inventory table. Actual bank-to-slot discovery, cryptographic device identity, battery protocol, and physical cutoff remain unimplemented.
- Current automated suite: 20 tests.


## Extension and overdue policy calculations (new)
`rental_policy.py` provides pure quote calculations:
- Extensions use the original rental's effective per-minute rate, rounded up to whole cents.
- Overdue fees have a configurable grace period, fee interval, and maximum cap.
- Defaults in the policy class are examples only ($3 per started hour after 5 minutes, capped at $15); operators must set and disclose actual terms before production.
- These functions do not charge a payment method, change a rental record, or disable a power bank. A future payment flow must obtain customer consent and a successful payment-provider confirmation before extending a rental.

## Multi-location network management (new)
The owner console now supports a basic multi-site hierarchy:
- `POST /api/v1/admin/locations` creates a venue/location with a display name and timezone. Duplicate names are rejected case-insensitively.
- `GET /api/v1/admin/locations` returns each location's machine count, registered-bank count, rental count, and recorded gross amount.
- `POST /api/v1/admin/machines/register` registers a machine code and display name, optionally assigning it to an active location. Duplicate machine codes and unknown locations are rejected. New machines start `offline` with the `disabled` hardware adapter.
- `GET /api/v1/admin/machines` returns the machine roster with location assignment and inventory/activity counts.
The dashboard includes forms for adding locations and registering machines. These endpoints remain local-development-only. Admin routes use the configured bearer-token gate described below. They do not provision or communicate with physical cabinets.

The automated suite has since expanded; see the current verified status below.

## Administrator API access control (new)
- All `/api/v1/admin/*` endpoints require `Authorization: Bearer <JUICED_ADMIN_TOKEN>` when the environment variable is configured.
- With no token configured, admin endpoints are accepted only when both the server bind address and client address are loopback. This is for local development only.
- The server refuses a non-loopback bind unless `JUICED_ADMIN_TOKEN` contains at least 32 characters.
- The owner dashboard provides a token field and keeps the entered token in browser `sessionStorage` only for the current session.
- This is a single shared development bearer token, not production identity management. Before public launch, add HTTPS/TLS termination, individual user accounts, role-based authorization, token rotation/revocation, rate limiting, and secure deployment configuration. Do not expose this development server directly to the public internet.
- Tests verify that missing and incorrect tokens are rejected and a valid configured token can access admin endpoints.

Latest automated suite at that development stage: 29 tests passing.

## Operations audit trail (new)
- `GET /api/v1/admin/audit?limit=50` returns the newest audit events; the requested limit is bounded to 1–200.
- Event metadata is decoded as structured JSON for the dashboard.
- The owner console displays recent location, machine, pricing, rental, payment-verification, and device-telemetry events where those actions emit audit records.
- This is an operational event log, not yet a tamper-evident compliance ledger or complete financial reconciliation report.

Latest automated suite at that development stage: 30 tests passing.


## Maintenance and customer support operations (new)
- `POST /api/v1/admin/maintenance` creates a machine maintenance record with category, description, and priority (`low`, `normal`, `high`, `urgent`).
- `GET /api/v1/admin/maintenance` lists recent open and resolved work, with open items first.
- `POST /api/v1/admin/maintenance/{id}/resolve` resolves an open maintenance record; repeat resolution is rejected.
- `POST /api/v1/admin/support-cases` creates a support case, optionally linked to a known rental and/or machine.
- `GET /api/v1/admin/support-cases` lists recent cases; `POST /api/v1/admin/support-cases/{id}/status` updates status to `open`, `in_progress`, `resolved`, or `closed`.
- These are internal operations queues, not customer-facing authenticated support accounts or an email/SMS notification system. All create/status changes emit audit events.

Latest automated suite: 36 tests passing.


---

## Current verified status (December 26, 2026)

This section supersedes older status/count statements above.

- Automated tests: **36 passing** (`python3 -m unittest discover -s tests -v`).
- The owner console supports locations, machine registration, pricing, inventory records, rental overview, and an operational audit list. Maintenance and support queues are available through admin APIs; dashboard screens for these queues are still to be built.
- Admin endpoints use a configurable bearer token; without one, admin access is loopback-only. This is not individual user login or role-based access control.
- Rental quote validation enforces 1–10,080 minutes, five-minute quote expiry, single-use quotes, and idempotency keys bound to the original quote and customer.
- The local development webhook is hard-restricted to loopback clients. It is a simulator only, not Stripe.
- The customer kiosk can display server-side prices and create quotes. It cannot take a real payment or release/return a bank.
- The hardware adapter remains disabled. No supplier platform/API is used.

See `openapi.yaml` for the current API contract and `SECURITY_AND_RELEASE_GATES.md` for production blockers. Do not expose this development server directly to the public internet.

## Expanded business operations (local prototype)

The local API now includes customer directory records and rental history, automatic customer-reference creation when a rental is initiated, venue update/deactivation and machine reassignment, power-bank inventory status changes, advertising campaign creation/targeting/status and impression/click event recording, network/venue reporting, rental extension quote persistence, and overdue-fee previews. The owner dashboard surfaces customer, campaign, reporting, and maintenance/support sections.

Important boundaries:
- Customer records use a customer reference. No customer self-service authentication, password handling, or account recovery is implemented.
- Campaign creative URLs are stored and targeted; the kiosk does not yet fetch/render remote ad assets or autonomously record verified viewability. Ad events are currently API-recorded test/telemetry events.
- Extension quotes and overdue previews do not charge cards, update an actual rental expiry, or disable a power bank.
- Inventory status changes update software records only and do not dispense, retrieve, or electrically disable a bank.
- Venue, customer, and campaign APIs remain protected by the development admin-token model; production user/role accounts and tenant isolation are not implemented.
- The reporting endpoint is based on records in this local SQLite database. Gross recorded is not a Stripe settlement or bank-deposit reconciliation.
- Deployment and production release work is intentionally out of scope for this build.

## Additional owner-console work (December 2026)

- Venue rows now expose edit and activate/deactivate actions; machine rows expose venue reassignment.
- Power-bank inventory supports machine/slot assignment with a uniqueness check that prevents two registered banks occupying the same machine slot.
- Campaign creation accepts start/end timestamps. The kiosk can retrieve currently eligible, targeted HTTPS image creatives through `/api/v1/kiosk/ads?machine=...`; creatives are treated as image URLs, never executable HTML. This is a display feed only, not verified impression/viewability measurement.
- Network reports support paired date filters and CSV export from the owner console.
- Paid/active rental rows expose extension quote previews. Quotes are recorded for audit but are not charged and do not alter rental expiry.
- Dashboard templates use an HTML escaping helper for several dynamic fields. This remains a prototype and needs a full security review before public exposure.

New endpoints:
- `POST /api/v1/admin/banks/assign` — assign a bank to a machine and slot; software inventory only.
- `GET /api/v1/kiosk/ads?machine=CODE` — return active targeted HTTPS creatives for kiosk display.

All physical release/return commands remain disabled. The development payment simulator is not a live Stripe integration. Do not expose this local prototype publicly.


## Battery health summary (software-only update)
- `GET /api/v1/admin/battery-health` reports low battery (20% or less), low reported health (70% or less), stale telemetry (older than 10 minutes or never reported), unknown battery percentage, in-use count, and charging count.
- The owner dashboard displays these counts above the portable-bank inventory table.
- Telemetry remains explicitly unverified development data until devices authenticate and the real controller protocol is validated. This summary does not send hardware commands.
- Network performance reporting defaults to all-time totals; date-range controls are intentionally omitted from the owner dashboard.
