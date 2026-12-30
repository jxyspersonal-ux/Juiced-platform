# JUICED operational observability

This document covers service operations beyond the existing process liveness and database readiness probes. The API liveness endpoint and read-only `/ready` dependency probe are not station-health indicators.

## Separate operational signals

Do not collapse these states into one green/red status:

- **API live:** the process can respond to HTTP.
- **API ready:** the configured database can answer a read-only connectivity probe.
- **Station online:** the backend received a recent authenticated heartbeat, using the same configured heartbeat timeout as the owner dashboard.
- **Payment succeeded:** the payment provider confirmed the payment.
- **Dispense confirmed:** correlated station evidence confirms the physical dispense.

A recent heartbeat does not prove battery inventory or release capability. Payment success does not prove dispense. Keep physical-release controls disabled until supplier protocol evidence and controlled hardware validation are approved.

## Request correlation and access logs

The API middleware returns a request ID as `X-Request-ID`. It reuses a caller-supplied ID only when that value is a valid UUID, and otherwise generates a random one, so arbitrary header text never reaches the logs.

Each request completion log is one JSON record containing only:
- event name;
- generated request ID;
- HTTP method;
- route template (not the raw URL);
- response status and a coarse error class;
- elapsed milliseconds.

Never log raw URLs or query strings, authorization/cookie headers, request or response bodies, webhook payloads, exception text, customer contact details, payment identifiers, or station credentials. Route templates must be used instead of concrete paths so resource IDs do not become log dimensions. Redaction must occur before the logging sink.

Operators should use the response's `X-Request-ID` to locate the corresponding sanitized server record. A missing ID in a client report should not prevent triage by time window and route.

## Alerting defaults

These are initial configurable thresholds, not measured production baselines. Tune after collecting staging and venue traffic.

| Signal | Initial threshold | Response |
|---|---|---|
| Readiness | 2 consecutive failures, 30 seconds apart | Check API and database; do not blindly restart. |
| HTTP 5xx rate | Above 5% in 5 minutes, minimum 20 requests | Correlate request IDs and normalized error classes with deploy history. |
| API p95 latency | Above 1,000 ms in 5 minutes, minimum 20 requests | Inspect database latency and worker contention. |
| Station heartbeat | More than 2 × configured heartbeat timeout | Treat that station as offline; check station power/network/app separately. |
| Unresolved rental exception | Any payment/dispense mismatch older than 5 minutes | Reconcile payment and physical evidence independently; never replay a dispense automatically. |

Low-volume deployments need minimum request counts to avoid noisy percentage alerts.

## Known observability gaps

- Request correlation and sanitized request-completion logging are implemented in the API middleware; tests must assert that query values and client-supplied request IDs never appear in logs.
- The authenticated `/api/v1/admin/operations/status` endpoint now reports aggregate heartbeat health and aged payment/dispense mismatches using configurable thresholds. It is a read-only snapshot, not an alert-delivery service.
- Stripe event receipt is persisted, but durable processing outcome, retry count, completion time, and normalized failure reason are not yet fully modeled. Do not alert on receipt as if it means successful processing.
- External monitoring/alert delivery and durable webhook processing outcomes remain outstanding.
- External monitoring/alert delivery should be an optional adapter with bounded timeouts. It must not make outbound network calls when disabled.

## Required safety behavior

- Monitoring must never trigger hardware polling, serial writes, battery release, or payment operations.
- Do not auto-retry an uncertain physical dispense.
- Do not expose credentials, raw customer identifiers, or payment secrets in dashboards or logs.
- No hard-coded secrets, production deployment, or live payment activity.


## Read-only operator status snapshot

The authenticated `GET /api/v1/admin/operations/status` endpoint provides a compact aggregate snapshot:

- API responding and database connected (the route itself requires a working database session).
- Registered station counts split into online, late, stale, and never-seen using the configured heartbeat timeout.
- Aged rentals in explicit payment/dispense mismatch states.
- Alert codes and severity labels derived from those counts.
- An explicit `physical_station_health_verified: false` field so API/heartbeat status is not misrepresented as physical controller health.

Thresholds are configurable through `JUICED_HEARTBEAT_TIMEOUT_SECONDS`, `JUICED_STALE_HEARTBEAT_MULTIPLIER`, and `JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS`. Values are bounded in the API. The endpoint does not expose station identifiers, names, customer data, payment IDs, or raw errors. It does not poll a station, mutate records, send external alerts, or dispatch hardware commands. External alert delivery and durable Stripe webhook processing outcomes remain separate work.
