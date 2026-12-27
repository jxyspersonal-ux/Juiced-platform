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
