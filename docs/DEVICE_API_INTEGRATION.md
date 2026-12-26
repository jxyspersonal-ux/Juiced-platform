# JUICED Device Cloud API Integration Notes

## Source and scope

This note records the vendor's **Mini Device Operational Control API Interface Document** supplied to the JUICED project. It describes the Coolink/TERMS cloud API used to communicate with the sharing power station. It is separate from Stripe Terminal, which handles card-present payments.

The vendor document states that the formal environment uses HTTPS. The test environment may use HTTP; JUICED must not send production credentials over HTTP. The vendor must provide the account-specific API base URL and configured credentials before a live integration can be attempted.

## Control-plane sequence

1. JUICED sends a POST request to the vendor TERMS API using the configured API URL and interface selector.
2. TERMS accepts/forwards the instruction to the station.
3. The station processes the instruction and reports operation data back through TERMS.
4. TERMS forwards the device callback to JUICED's configured Token URL.
5. JUICED validates and records the callback, then responds with the literal acknowledgement `success` to complete that callback exchange.

**Important:** The immediate API response `code: 0` / `msg: successful operation` means the request was accepted/forwarded. It is not proof that a battery was physically dispensed. Rental state must be advanced only after the correlated device callback confirms the result.

## Common request fields

The document lists these common fields:

- `AppID`
- `SecretKey`
- `did` — device identifier

Do not store or log `SecretKey`. Keep vendor credentials server-side, not in the Android APK or browser.

The vendor document identifies the station by `DIDINFO` in device messages and specifically says to use it as the unique station identity even where `STATIONID` varies by hardware version. JUICED should bind each vendor `did` / `DIDINFO` to one internal machine record.

## Documented control operations

The vendor document lists the following interface selectors:

| Operation | Vendor selector | JUICED use |
|---|---|---|
| Query battery / slot information | `query_confirm` | Read-only inventory and slot checks |
| Lock slot | `slot_lock` | Maintenance / safety control |
| Unlock slot | `slot_unlock` | Maintenance only; not a rental dispense |
| Manual pop-up | `popup_confirm` | Debug/manual operation; never use for normal rentals |
| Reboot station | `reboot` | Restricted maintenance operation |
| Synchronize battery data | `sync_battery` | Refresh inventory and slot telemetry |
| Rent a specified cable type | `popup_confirm_with_cable` | Candidate normal rental command |
| Set electronic lock mode | `edit_lockmode` | Restricted; document says firmware v0.0.0.8+ |

The cable-rental operation accepts:
- `cable`: 1 = Lightning; 2 = Micro-USB + Lightning; 3 = Type-C + Micro-USB + Lightning.
- `orderid`: integer order identifier.

The document says cable-rental calls must be more than 11 seconds apart. Enforce a server-side rate limit and a unique order ID before any future activation.

## Rental callback interpretation

For `popup_confirm_with_cable`, the document describes these callback status values:

- `0`: communication successful; this is not yet confirmation that the battery was taken.
- `1`: rental succeeded and battery was taken.
- `3`: network delay exceeded 30 seconds.
- `7`: infrared anomaly.
- `8`: motor fault.
- `30`: order could not execute because synchronization time was unsuccessful.
- `31`: new order blocked because a previous order is incomplete.
- `32`: order should be canceled after the device sent `STATUS=0` three times without receiving the acknowledgement.

The callback also includes order, station, slot, inventory, and battery identifiers/telemetry. Correlate by internal rental ID mapped to vendor `orderid`, plus the stable device identity. Reject unknown, duplicate, late, or mismatched callbacks safely.

## Device presence and telemetry

The document describes device-originated `login`, `heartbeat`, `return_back`, and `return_key` messages. A station login and heartbeat are acknowledged with the literal `success`. Heartbeats include station status, slot state, inventory counts, battery type, and telemetry. Successful and failed return callbacks provide return details.

JUICED should store raw callback payloads securely for audit, parse them into typed fields, and track heartbeat freshness separately from rental state.

## Vendor error codes

The document lists errors including invalid interface address (1), invalid AppID (2), user unavailable (3), credential mismatch (4), missing required parameters (5), unknown device (6), device not assigned to user (7), station offline (8), no rentable battery (9), no usable battery (10), cable operation rate limit (11), invalid parameters (12), and unsupported device model (15). Map these to safe operator-facing errors; never retry a dispense blindly after an ambiguous timeout.

## Required vendor confirmations before implementation

Obtain and verify, in writing:

1. The account-specific HTTPS API base URL for the production account and the test URL.
2. AppID, SecretKey delivery/rotation procedure, and device `did` / `DIDINFO` mapping.
3. The exact HTTP request encoding and parameter placement for each operation (the PDF does not fully specify all serialization details).
4. The exact callback URL registration process, callback authentication/signature mechanism, retry behavior, and timeout semantics.
5. Whether `orderid` must be numeric, its uniqueness scope, and how an operator reconciles an ambiguous or stuck order.
6. The exact TS58 firmware version and whether it supports `popup_confirm_with_cable` and `edit_lockmode`.
7. A test station and safe test procedure for query, dispense, return, and fault simulation.

## JUICED safety rules

- Keep the real hardware adapter disabled until the request/response and callback protocol is verified against a test station.
- Never treat a TERMS acceptance response as proof of physical dispense.
- Start the rental clock only after a valid, correlated callback reports `STATUS=1`.
- A timeout or ambiguous status must enter a reconciliation state; do not issue a second dispense automatically.
- Keep manual pop-up, slot unlock, reboot, and lock-mode operations out of the customer rental path.
- Do not let a Stripe payment callback directly operate the cabinet. Payment confirmation and device dispense are separate, correlated state transitions.
