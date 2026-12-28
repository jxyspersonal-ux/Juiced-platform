# JUICED operational health and privacy-safe monitoring

This document defines the first implementation slice for issue #31. It is deliberately separate from the customer kiosk, rental idempotency, APK signing, venue commission accounting, launch runbook, and TS58 protocol work.

## Health is not station functionality

The API process, its database dependency, each station's heartbeat, and physical battery dispensing are separate signals. An API can be healthy while a station is offline; a recent heartbeat does not prove that a battery can be dispensed or returned. Never turn an API health result into a physical-functionality claim.

## Endpoint contract

### Liveness: `GET /health/live`

- Return HTTP 200 with a fixed, minimal response when the process can serve HTTP.
- Do not query the database, Stripe, vendor services, or stations.
- Keep this endpoint useful during dependency outages.
- Do not include environment variables, service URLs, exception text, credentials, or dependency details.

### Readiness: `GET /health/ready`

- Return HTTP 200 only after a bounded database connectivity check (`SELECT 1`) and verification that the schema prerequisites for the running API are present.
- Return HTTP 503 on database connection failure, missing required tables, or schema-inspection failure.
- Do not call Stripe or the hardware vendor as part of readiness. External-provider availability is a separate signal and must not make a healthy API process appear dead.
- Return only a stable status and a generic reason code, such as `database_unavailable` or `schema_incomplete`; never return SQL, hostnames, connection strings, stack traces, or table contents.

The current `GET /health` returns a vendor-readiness value alongside API status. Preserve compatibility only as needed; do not use it as a substitute for the two explicit contracts above.

## Request correlation and logging

Every inbound HTTP request should receive a server-generated request ID unless a syntactically valid, bounded correlation ID is supplied by a trusted upstream. Return the ID in an `X-Request-ID` response header. Propagate it through application logs and webhook processing logs where the same request context exists.

Emit one structured completion record with:
- UTC timestamp;
- request ID;
- HTTP method and route template (not the raw URL or query string);
- response status and normalized error class;
- elapsed milliseconds;
- a coarse outcome such as `success`, `client_error`, or `server_error`.

Do not log request or response bodies, authorization headers, cookies, query strings, payment-provider payloads, or arbitrary exception messages. Do not use customer identifiers, email addresses, phone numbers, payment intent IDs, or raw station tokens as log dimensions. A station DID may be represented by a keyed, non-reversible operational pseudonym if station-level correlation is required.

Redaction must happen before a value reaches the logging sink, not as a dashboard display filter. The deny-list includes bearer tokens, API keys, Stripe secret/restricted keys, webhook signing secrets, passwords, card/PAN/CVC data, payment-method data, customer contact details, and raw webhook bodies. Error responses must use stable public messages and must not serialize exception objects.

## Initial alert signals and thresholds

Thresholds should be environment-configurable, validated at startup, and documented with defaults. Monitoring must be optional in local development and must not require a paid vendor.

| Signal | Initial default | Alert condition | Operator response |
|---|---:|---|---|
| API readiness | 1 failed check | 2 consecutive failed checks, 30 seconds apart | Check API process and database service; do not restart blindly. |
| API server errors | 5-minute window | 5xx rate above 5% with at least 20 requests | Inspect request IDs and sanitized error classes; compare deploy/change history. |
| API latency | 5-minute window | p95 above 1,000 ms with at least 20 requests | Inspect database latency and worker contention before scaling. |
| Station heartbeat | Existing default timeout: 90 seconds (minimum 15 seconds) | Station exceeds 2 × configured timeout | Treat that station as offline; verify Wi-Fi/power and station app separately. |
| Webhook processing | No durable processing outcome currently modeled | Alert only after received/processed/failed state and attempt timestamps are persisted; then alert on 3 consecutive failures or oldest pending age above 5 minutes | Inspect event correlation and retry state; do not replay blindly. |
| Rental/payment exceptions | Existing explicit states include `paid_waiting_for_dispense` and `dispensed_waiting_for_payment` | Any unresolved exception older than 5 minutes | Reconcile payment and dispense evidence independently; never infer dispense from payment success. |

Minimum request counts prevent noisy percentage alerts on a nearly idle first-location deployment. Thresholds are starting defaults, not claims about measured production baselines. Tune only from observed staging/venue traffic.

## Station status summary

The operator view should report API readiness separately from a per-station list containing:
- configured/unconfigured identity state;
- online/offline heartbeat state and heartbeat age;
- last known station-reported event time;
- unresolved rental/command exception counts, when queryable.

Use the existing heartbeat timeout configuration consistently. A station with no heartbeat is offline/unknown, not healthy. Do not expose credential values or infer battery inventory/dispensing capability from heartbeat alone.

## Implementation boundaries and known data gaps

- The current `Machine` model has `last_heartbeat_at`; heartbeat events update it. The admin machine list already derives online/offline from `JUICED_HEARTBEAT_TIMEOUT_SECONDS` (default 90, minimum 15).
- The current `/health` handler reports vendor readiness but does not perform an explicit database readiness check.
- `StripeEvent` currently stores event ID, event type, and received time only. It does not persist processing outcome, failure class, retry count, or completion time. Do not claim webhook failure monitoring is implemented until that durable lifecycle exists.
- Rental status and device-command status are available for exception counts. Payment success and physical dispense confirmation remain independent facts.
- Do not add a background monitoring thread that makes external calls from the API process. Export metrics or send alerts through an optional, separately configured adapter with bounded timeouts and no credentials in source control.
- Keep hardware release disabled. Monitoring changes must not invoke command polling, serial access, or physical release.

## Test requirements

1. Liveness returns 200 while the database is unavailable.
2. Readiness returns 503 for database connection failure and missing required schema; it returns 200 for a valid schema.
3. Health payloads contain no dependency URL, secret, SQL, stack trace, or station credential.
4. Request IDs are returned and consistently appear in sanitized request completion logs.
5. Authorization headers, query values, webhook bodies, customer contact fields, and payment secrets never appear in captured logs or error responses.
6. Error classification and alert threshold evaluation are deterministic and testable with a fake clock/metrics source.
7. Heartbeat alerting uses the same configured timeout as the operator machine list and treats missing heartbeat as offline/unknown.
8. Webhook alerts remain disabled until durable processing outcomes exist; tests must prevent treating mere receipt as successful processing.
9. Monitoring disabled mode performs no outbound network calls.
10. All tests run without live Stripe, production services, or hardware access.

## Safe operator interpretation

- **API ready** means the API can reach its required database schema.
- **Station online** means the backend received a recent authenticated heartbeat.
- **Payment succeeded** means the payment provider confirmed payment.
- **Dispense confirmed** means the station reported the event and the backend accepted the correlated evidence.
- None of these signals substitutes for another.
