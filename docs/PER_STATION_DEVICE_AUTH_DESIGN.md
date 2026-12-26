# Per-station device authentication design

Status: design decision for Issue #4. This document does not enable hardware commands.

## Security objective

A credential provisioned to station A must never authorize station B. The server must derive station identity from the authenticated credential, not from a caller-supplied `station_did` field or query parameter.

## Proposed data model

Add a `DeviceCredential` table with:
- `id`: opaque credential record ID.
- `machine_id`: foreign key to the registered machine.
- `token_hash`: SHA-256 hash of a randomly generated high-entropy token; never store the raw token.
- `created_at`, `last_used_at`, `expires_at`, `revoked_at`.
- Optional `label` and `created_by` audit metadata.

Generate at least 32 random bytes per credential. Display the raw token only once at provisioning/rotation. Compare hashes in constant time. Do not log authorization headers or raw tokens. Keep admin credentials separate from device credentials.

## Request authorization

Replace the global `require_device` dependency with a dependency that:
1. Parses a strict Bearer token.
2. Hashes it and finds one active, non-expired credential.
3. Loads the associated Machine.
4. Returns an authenticated device context containing the machine ID and its registered station DID.
5. Rejects revoked, expired, unknown, or unassigned credentials with a generic 401/403 response.

For station-scoped routes, remove identity authority from client input:
- Command polling: use the authenticated device's station DID; ignore/reject a supplied DID.
- Hardware events: require the event DID to match the credential's station DID, or remove it from the wire model and derive it server-side.
- Serial diagnostics: same rule; metadata-only validation remains in force.
- Device rental status: verify the rental belongs to the authenticated machine/station before returning it.
- Terminal connection-token and PaymentIntent creation: verify the rental is assigned to the authenticated machine/station, not merely that the caller has any device token.
- Heartbeat and return/dispense callbacks: enforce the same machine ownership check.

Admin routes remain protected by admin authentication and must not accept device credentials as admin authority.

## Migration and rollout

1. Add the credential table and indexes with a forward-only migration.
2. Add admin-only provisioning and revocation endpoints. Return a new raw token once; subsequent reads return metadata only.
3. Provision one credential per physical station through a controlled owner workflow.
4. Update the Android kiosk to receive/store its own credential using Android Keystore-backed storage; never embed a fleet-wide token in the APK.
5. Add a short, explicit migration window only if required. During that window, legacy shared-token access must be separately feature-flagged, time-limited, visibly warned, and disabled by default in production. Never silently map the shared token to every station.
6. Revoke the legacy token after all devices are provisioned and verified.

## Required automated tests

- Station A can poll only station A commands.
- Station A cannot poll station B commands by changing a query parameter.
- Station A cannot post a hardware event or diagnostic claiming station B.
- Station A cannot fetch station B rental status or create/access its payment resources.
- Revoked and expired credentials are rejected immediately.
- Rotating station A's token invalidates the old token without affecting station B.
- Unknown tokens, malformed Bearer headers, and missing machine mappings fail closed.
- No response, log, or audit record exposes raw credentials.

## Release gates

Do not enable local hardware release, vendor dispatch, live Stripe, or production deployment as part of this change. Require a security review, migration rehearsal, Android Keystore validation, and passing backend plus Android tests before any pilot.
