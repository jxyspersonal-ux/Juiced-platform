# Station-authenticated kiosk ad analytics contract

Status: design contract only. This document does not enable kiosk event ingestion.

## Why this boundary exists

The public kiosk ad feed is currently addressed with a caller-supplied machine code. The existing `POST /api/v1/admin/ad-events` route is administrator-authenticated and accepts a caller-supplied machine code. A remotely deployed kiosk must not receive an administrator credential, and a public machine code is not proof of station identity.

The station credential and station-identity contract is owned by the station-authentication work (issue #4 / issue #23). This feature must integrate with that contract; it must not create a second token format, alias a provider token, or infer station identity from query/body data.

## Required request flow

1. The native kiosk/device layer authenticates with its provisioned, station-bound credential using the approved device-authentication middleware.
2. Middleware resolves the credential to one registered machine and supplies that trusted machine ID to the request handler.
3. The kiosk web layer receives only a narrow event-posting bridge from the native host. It must not contain the credential, admin token, or any secret in HTML, JavaScript, URL parameters, local storage, or browser-visible configuration.
4. The event handler validates campaign state, schedule, and the trusted machine's campaign target assignment.
5. The handler persists an event with server-generated timestamp and a bounded opaque session reference.
6. Owner reporting reads the same `ad_events` rows; no client-supplied machine identifier participates in attribution.

If the approved station-auth middleware is not available, the event endpoint must remain unavailable rather than falling back to admin credentials or public machine codes.

## Proposed endpoint contract

`POST /api/v1/kiosk/ad-events`

Authentication: required station-bound device credential. Machine identity comes exclusively from the authenticated request context.

Request JSON:
- `campaign_id`: required campaign identifier.
- `event_type`: exactly `impression` or `click`.
- `event_id`: required client-generated opaque UUID used as the idempotency key.
- `session_ref`: optional opaque, random, short-lived session reference; maximum 64 characters. Never an email, phone, customer ID, rental ID, advertising ID, or other persistent personal identifier.

The request must not accept `machine_id`, `machine_code`, `station_did`, or a caller-selected station identity. Unknown identity fields should be ignored or rejected consistently; they must never override the authenticated identity.

Responses:
- `201`: event recorded.
- `200`: same event ID already recorded for the same station/campaign/type; return the existing event without incrementing counts.
- `400`: malformed event payload.
- `401`: missing/invalid/revoked station credential.
- `403`: authenticated station is not targeted by the campaign.
- `404`: campaign not found.
- `409`: campaign inactive or outside its configured schedule.
- `429`: station event rate limit exceeded.

## Event semantics

- Impression: send only after the creative has actually become visible in the kiosk viewport, not when the feed is fetched or an ad is merely selected in memory.
- Click: send only from an explicit user activation of that creative's call-to-action. Automatic rotation, video playback, or panel focus is not a click.
- Retries: reuse the same `event_id` for the same logical event. Generate a new ID only for a new impression opportunity or a distinct click.
- Attribution: campaign must be active, within its schedule, and targeted to the authenticated machine at ingestion time.
- Timestamp: use server time for reporting and schedule checks.
- Rate limiting: enforce per-station limits and a reasonable duplicate/retry window. Never use a session reference as the sole idempotency key.

## Storage and migration requirements

The current `ad_events` table has no idempotency key. Before endpoint activation, add an additive migration with a unique constraint on the event ID scoped to the station (or a globally unique event ID), and retain existing event rows. Do not rewrite historical analytics.

Do not expose credentials in campaign feed responses. Do not log authorization headers, credential hashes, session references, or raw event payloads.

## Required automated tests before activation

- Missing, malformed, unknown, and revoked credentials are rejected.
- Station A cannot attribute an event to Station B by supplying a body/query machine code or DID.
- Authenticated station can record an impression/click only for its own targeted active campaign.
- Untargeted, paused, not-yet-started, and expired campaigns are rejected.
- Duplicate `event_id` retries do not increment impression/click totals.
- Session references are bounded and reject or normalize oversized values without storing personal data.
- Rate limits apply per station and do not depend on a caller-controlled station identifier.
- Kiosk HTML/JavaScript contains no admin token or station credential.
- Campaign dashboard counts reflect accepted events exactly once.

## Activation gate

This feature is analytics-only. It must not initiate payments, rentals, serial commands, dispensing, or battery returns. Keep the endpoint disabled until the station-authentication middleware from issue #4 is merged and its station-isolation/revocation tests pass.
