# TS58 Hardware Capture and Protocol Validation

## Purpose

This workflow preserves supplier-approved, read-only TS58 UART observations as immutable offline fixtures, replays the original read boundaries through the incremental decoder, and validates only protocol rules supported by evidence.

It is deliberately offline. Fixture replay never opens a UART, writes serial data, releases a battery, initiates a payment, or changes a station.

## Capture record requirements

Each fixture must retain:

- A unique capture ID.
- Station model and exact firmware/build version.
- Physical device port and serial settings used for the approved capture.
- Capture method and operator notes.
- Supplier approval reference identifying the approved read-only capture window.
- Capture start and end timestamps in ISO-8601 UTC.
- Explicit serial settings: baud, data bits, parity, and stop bits (currently only the vendor-observed 115200 8-N-1 profile is accepted by the fixture model).
- Every raw read chunk as exact hexadecimal bytes, without trimming, decoding, delimiter removal, or normalization.
- An ISO-8601 UTC timestamp for every read chunk, in monotonic order and within the declared capture window.
- A SHA-256 digest over the exact concatenated raw bytes.

The test-support model is in `Ts58CaptureFixture.kt`. It rejects malformed hex, invalid timestamps, missing approval provenance, unsupported or incomplete serial settings, chunk timestamps outside the declared capture window, non-monotonic chunk timestamps, and a mismatched raw-byte digest. Original chunk boundaries remain available to replay.

Do not commit station secrets, payment tokens, customer data, or other credentials in a fixture. Redact only by creating a separately identified derivative fixture; never overwrite the original evidence. Keep restricted raw captures in approved private storage if repository policy does not permit committing them.

## Read-only capture gate

Before any live capture:

1. Obtain supplier approval for a specific maintenance/capture window.
2. Confirm the supplier service has released the UART and identify the physical controller port. Do not assume that a device node existing or opening successfully proves the controller mapping.
3. Confirm the agreed serial settings and that capture is passive/read-only. The native probe must verify the already-configured TTY is byte-preserving (no input translation/stripping or software flow-control consumption, no output processing, no canonical buffering/local echo/signals, and receiver enabled); it must fail closed if any such setting is active. It must not call `tcsetattr` or modify supplier settings to force raw mode.
4. Record the exact firmware version, device identity, port, settings, start/end UTC timestamps, and approval reference.
5. Capture bytes only. No command transmission, no guessed probe sequence, and no physical battery operation.
6. Preserve each read chunk and its timestamp exactly; calculate SHA-256 immediately.

Opening or configuring a UART can interfere with the supplier service even if the file descriptor is opened read-only. Do not capture while ownership is uncertain.

## Offline replay

Use `Ts58CaptureFixtureReplay.replay(fixture, profile)` with a decoder profile supplied from documented evidence. Replay feeds chunks in their original order and at their original boundaries, returning each chunk's timestamp, raw hex, decoder counters, and verified frames.

The profile's delimiters, maximum frame size, and integrity verifier must come from evidence for the same firmware family. The synthetic delimiters used by unit tests are test scaffolding only. No production TS58 receive profile is currently approved.

## Checksum validation boundary

The supplier APK reverse engineering supports the following **outbound** envelope: `{commandId@payload<crc>}`, where the CRC is CRC-16/MODBUS over `payload + stationSecret`, rendered as four lowercase hexadecimal characters. `Ts58OutboundChecksumFixtureVerifier` validates that recovered outbound body format offline.

This does **not** establish that inbound telemetry uses the same envelope, checksum coverage, secret handling, or acknowledgement format. Do not apply the outbound verifier to received bytes unless the supplier confirms that receive rule for the captured firmware.

The CRC implementation is also checked against the standard CRC-16/MODBUS check vector `123456789 -> 4B37`. That generic vector validates the algorithm implementation, not a TS58 receive frame.

## Telemetry parser validation

After (and only after) a separately verified frame layer extracts the payload, run `Ts58TelemetryParser.parse(payload)`. Existing parser examples cover `heartbeat`, `return_back`, and `return_key`. They are parser contract/unit-test examples, not a substitute for raw supplier-approved captures.

For every real capture, record the observed payload bytes and compare the parser result with a supplier-confirmed interpretation. Unknown fields remain data; unsupported ACT values, duplicate keys, malformed fields, empty values, and oversized payloads are rejected.

## Current evidence gaps

No supplier-approved raw receive capture has been added yet. Therefore:

- No production TS58 receive delimiter or frame-size profile is asserted.
- No inbound checksum rule or receive acknowledgement mapping is asserted.
- Existing parser examples are not labeled as captured hardware evidence.
- No command allowlist is enabled; hardware dispatch remains disabled.

A fixture becomes a confirmed golden example only after its provenance, firmware identity, raw-byte hash, framing rule, checksum direction/coverage, and decoded payload interpretation have been independently reviewed and approved.
