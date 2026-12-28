# TS58 Capture, Protocol Validation, and Uncertain-Release Plan

Status: engineering plan only. No hardware access, serial writes, dispense, or live payment is authorized by this document.

## 1. Current evidence boundary
- The vendor APK configures SeriesService on /dev/ttyS7 at 115200 baud. This is evidence of the vendor service configuration, not proof that this UART is connected to the battery controller.
- Other serial paths found in the vendor APK are candidates only.
- The vendor APK contains a recovered authenticated frame pattern and CRC implementation. Treat the implementation as a hypothesis until checked against supplier-approved raw captures.
- BW,<epoch-seconds>,<queued-order> is a recovered outbound string shape, not proof of order schema or physical action.
- No command ID, payload meaning, port mapping, acknowledgement, or dispense semantics may be inferred from an uncorrelated response.

## 2. Phase A — metadata-only station inventory
Before opening any serial device:
1. Record TS58 model, serial number, Android version, firmware/build identifiers, app package/version, and current supplier service state.
2. Record candidate device-node existence and permissions only. Do not open, read, write, chmod, or change ownership.
3. Record the source of each candidate path (vendor APK reference, OS metadata, or supplier confirmation).
4. Confirm written supplier authorization and the exact supported read-only diagnostic procedure before attempting a port open.
5. If the supplier service is running or exclusive port ownership is unclear, stop and request a supported maintenance procedure.

## 3. Phase B — approved raw capture
Only after supplier authorization and confirmation that the selected interface is read-only:
- Preserve original bytes exactly; do not normalize, trim, decode-and-reencode, or discard unknown bytes.
- Record monotonic and wall-clock timestamps, capture start/end, device identity, firmware, app/service state, candidate port, baud/configuration as supplier-confirmed, operator/procedure, authorization reference, and fixture SHA-256.
- Separate TX and RX streams. For a strictly read-only capture, TX must remain empty and be verified empty.
- Record gaps, truncation, read errors, and buffer overflow explicitly.
- Store captures as immutable fixtures; never replace a raw capture with a decoded representation.

## 4. Phase C — offline decoder validation
- Replay fixtures offline only; no station connection or transport is needed.
- Test valid frames, incomplete frames, concatenated frames, malformed delimiters, non-ASCII bytes, invalid checksum, truncated payload, unknown command IDs, and duplicate messages.
- Validate CRC only against supplier-approved examples with known expected inputs and outputs. Keep independent known-answer vectors separate from captured frames.
- Assert parser output preserves raw bytes and reports parse errors rather than silently repairing or guessing.
- Telemetry fields must be typed and range-checked; unknown fields remain preserved as raw metadata.
- Require each claimed command/response mapping to cite a fixture and supplier documentation.

## 5. Phase D — release/acknowledgement reconciliation
- Assign a stable station identity and globally unique order/command ID before any future authorized command.
- Persist intent and idempotency key before dispatch; record every attempt and response in a durable event log.
- A timeout or lost acknowledgement is an UNKNOWN outcome, not a failed dispense and not permission to resend.
- Reconcile UNKNOWN against authoritative station inventory and correlated device callbacks. Do not retry while physical outcome is uncertain.
- Only a correlated, documented dispense-success event can transition a paid rental to active.
- Duplicate, late, mismatched, or out-of-order acknowledgements must be idempotent and must not trigger a second release.
- Return events must be correlated by stable station identity and battery identity; unsuccessful return statuses do not close the rental.

## 6. Exit criteria
- Supplier-approved port mapping and read-only capture procedure.
- At least one provenance-complete raw capture for each required message type, with known expected interpretation supplied by the vendor.
- Offline decoder/checksum/telemetry tests pass against independent fixtures.
- Duplicate, timeout, lost-response, delayed-response, and uncertain-release tests prove no duplicate dispatch.
- Security review confirms station-scoped credentials, authenticated callbacks, and auditability.
- Physical dispense/return testing occurs only in a controlled supplier-approved test setup after explicit release authorization.

Until every applicable criterion is met, keep JUICED_HARDWARE_RELEASE_ENABLED=false, vendor live dispatch disabled, and Stripe in test mode.
