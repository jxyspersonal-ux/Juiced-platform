# JUICED station telemetry and uncertain-release reconciliation

## Safety boundary

Local hardware dispatch remains disabled. This workflow does not open a UART, infer serial frame boundaries, verify the TS58 transport checksum, or send actuator commands. `Ts58TelemetryEventMapper` accepts only a payload supplied by a separately verified transport/framing layer. Do not connect it to a serial reader until frame boundaries, checksum behavior, and UART ownership have been verified on the target machine.

## Telemetry mapping

- `ACT:heartbeat` becomes a `heartbeat` event. Each observation gets a fresh event ID; the outbox preserves that ID and exact payload across retries.
- `ACT:return_back` becomes `battery_returned` only when the battery ID and slot are valid and the station can resolve that battery to an existing JUICED rental. Replayed identical return payloads produce the same event ID.
- `ACT:return_key` is not treated as a successful return and is not translated into a dispense failure.
- Unknown, malformed, uncorrelated, or oversized payloads are rejected before entering the outbox.

The station must call `StationTelemetryIngestor.acceptVerifiedPayload` only after the transport/framing layer has independently verified and extracted one complete payload. The resulting event is synchronously persisted to `StationEventOutbox` before delivery. Failed requests remain queued and are retried with the same event ID and body.

## Operator reconciliation

1. Query `GET /api/v1/admin/hardware/reconciliation-queue` using an admin bearer token.
2. Inspect the command, station, rental, payment state, and recorded request time.
3. Physically inspect the machine and record an evidence reference in the operator's incident log.
4. Submit `POST /api/v1/admin/hardware/commands/{command_id}/reconcile` with:
   - station DID;
   - a new stable reconciliation event ID;
   - `confirm_dispense` or `confirm_no_dispense`;
   - `evidence_type: manual_inspection`;
   - evidence reference;
   - verified slot (and battery ID, when confirming a dispense).
5. The endpoint validates station/command/rental linkage and payment/request state, stores an immutable audit event, and updates rental/command state. Repeating the same event ID with identical evidence is idempotent; changing evidence under that ID is rejected.

A `confirm_no_dispense` decision sets the command to `reconciled_no_dispense` and the rental to `dispense_exception`. It does not queue another attempt. A confirmed dispense can activate the rental only when payment has already succeeded. No reconciliation decision sends a hardware command.

## Still blocked

- Verified serial framing and checksum validation.
- Confirmed TS58 telemetry-to-controller semantics for release outcome.
- Verified mapping between UART, controller, physical slot, and battery identity.
- Supplier-coordinated UART ownership / quiet-window approval.
- Physical hardware validation.

Until those are complete, do not enable local hardware dispatch or add an actuator call to the telemetry pipeline.


## Testable serial-frame verification layer

`SerialFrameDecoder` is an incremental, bounded framing component. It supports caller-supplied start/end delimiters and a caller-supplied integrity verifier, preserves partial frames across reads, separates concatenated frames, rejects integrity failures and oversized frames, and can be reset after a transport interruption.

There is intentionally **no production TS58 receive profile**. The current evidence describes parts of the supplier's transmit path; it does not establish the receive delimiter rules, checksum coverage/order, whether a receive checksum includes a secret, or the telemetry acknowledgement envelope. The decoder's unit tests use synthetic delimiters and a synthetic verifier strictly to validate buffering, boundary handling, bounded recovery, and verifier invocation. Those fixtures are not claims about TS58 firmware.

Before a TS58 profile can be added, capture supplier-approved receive bytes from the target controller and obtain confirmation of:
- start/end framing and escaping rules;
- maximum frame size and whether multiple frames can be coalesced;
- checksum algorithm, byte/character representation, covered byte range, and any secret inclusion;
- response/acknowledgement semantics for each telemetry action;
- whether the UART is shared with or owned by the supplier service.

Only then should a TS58-specific verifier and golden byte fixtures be added, followed by hardware-in-loop validation. The decoder is not wired to UART or telemetry ingestion and cannot enable actuator dispatch.
