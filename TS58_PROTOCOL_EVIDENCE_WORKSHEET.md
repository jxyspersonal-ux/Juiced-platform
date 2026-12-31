# TS58 protocol evidence capture worksheet

**Purpose:** provide a controlled record for supplier-approved, read-only protocol evidence. This worksheet is a documentation and provenance control only. It does not authorize opening the kiosk, connecting to UART, probing undocumented ports, sending serial bytes, releasing a battery, or enabling JUICED hardware dispatch.

## Safety and authorization gate

Before any capture, obtain written supplier authorization that identifies the device, permitted interface, permitted observation method, and whether the supplier service must remain running or be stopped. Obtain separate operator approval for the exact test. If the approved method or service state is unclear, do not capture.

For the current JUICED TS58 work, continue to preserve the existing constraints:
- No serial writes, command dispatch, physical battery release, or live hardware-control testing.
- Do not guess device paths, baud rate, framing, checksums, command bytes, or response semantics from incomplete evidence.
- Do not stop or modify the supplier service unless the supplier explicitly authorizes that exact action.
- Do not collect customer data, credentials, payment secrets, or unrelated device traffic.
- Keep captures local and access-controlled until reviewed and approved for repository inclusion.

## Capture record

Create one record per capture session. Do not combine captures from different devices, APK builds, operators, or authorization scopes.

| Field | Required | Description |
|---|---:|---|
| capture_id | Yes | Unique immutable identifier, e.g. TS58-2026-12-27-001. |
| captured_at_utc | Yes | ISO-8601 UTC timestamp with Z; retain original clock source. |
| operator | Yes | Responsible operator or approved team identifier. |
| device_model | Yes | Exact model printed on device; do not infer. |
| device_serial_or_asset_id | Yes | Asset identifier; redact publicly if it identifies a customer or site. |
| station_did | If known | Stable station DID as confirmed by supplier/device; do not infer. |
| supplier_authorization_ref | Yes | Ticket/email/document reference and authorization date. Store the authorization itself in the controlled evidence store. |
| authorization_scope | Yes | Exact read-only observation method and permitted interface. |
| supplier_service_state | Yes | Running/stopped/unknown, plus who authorized that state. |
| app_package | If relevant | Exact package name and version. |
| apk_sha256 | If relevant | SHA-256 of the exact APK inspected or installed. |
| firmware_version | If known | Exact observed version or unknown. |
| host_os | Yes | Host OS/version and capture tool/version. |
| transport | Yes | Approved transport only; include physical interface description supplied by vendor. |
| device_node | If approved | Exact path observed; never infer from a candidate list. |
| serial_parameters | If approved | Exact vendor-confirmed baud, data bits, parity, stop bits, and flow control. Use not authorized or unknown where not confirmed. |
| capture_method | Yes | Tool, command, version, and whether passive/read-only. |
| fixture_id | If replayed | Identifier for the isolated fixture/test setup. |
| raw_artifact_path | Yes | Restricted storage path for unmodified raw capture. |
| raw_artifact_sha256 | Yes | SHA-256 of the raw artifact before any decoding or redaction. |
| notes | No | Observations only; separate facts from hypotheses. |

## Raw capture preservation

- Preserve original bytes exactly. Do not normalize line endings, strip padding, decode/re-encode, or edit the original artifact.
- Record timestamps and direction (device-to-host / host-to-device) only where the approved capture tool provides them reliably.
- If direction or timestamps are unavailable, record that limitation; do not fabricate them.
- Keep decoded text, screenshots, packet summaries, and redacted copies as separate derived artifacts with their own hashes and explicit parent-artifact reference.
- Record dropped bytes, buffer overflow, truncation, tool errors, and clock drift. An incomplete capture must be marked incomplete.
- Never put tokens, passwords, customer records, or payment data in a fixture committed to Git.

## Message/fixture annotation

For each frame or message, annotate only facts visible in the raw capture:

| Field | Description |
|---|---|
| frame_index | Zero-based order within the capture. |
| timestamp | Original timestamp, if available. |
| direction | device_to_host, host_to_device, or unknown. |
| raw_offset | Byte offset in the immutable raw artifact. |
| raw_length | Number of bytes represented. |
| raw_hex | Exact bytes as hex, copied without alteration. |
| decoded_view | Optional derived interpretation; label as hypothesis until independently verified. |
| provenance | Supplier document, approved capture, or fixture reference supporting the interpretation. |
| confidence | observed, supplier_documented, replayed, hypothesis, or unknown. |
| reviewer | Person who reviewed the annotation and date. |

Do not label a byte sequence as a release, return, acknowledgement, success, checksum, or error command based solely on a guessed pattern. Keep hypotheses separate from verified protocol facts.

## Decoder replay and validation record

Replay only previously approved, immutable fixtures through an offline decoder. Replay must not connect to the TS58, open a serial device, or transmit bytes.

Record:
- decoder source commit and build identifier;
- fixture ID and raw SHA-256;
- expected output and the independent source for that expectation;
- actual output and test result;
- malformed/truncated/unknown-frame behavior;
- whether replay is deterministic across repeated runs;
- reviewer and review date.

A fixture with unknown semantics can validate byte preservation and parser safety, but it cannot validate command meaning or authorize hardware dispatch.

## Review and approval checklist

- [ ] Written supplier authorization is stored and covers this exact capture method.
- [ ] Device identity and authorization scope are recorded.
- [ ] Capture method is confirmed passive/read-only.
- [ ] Raw artifact is immutable and its SHA-256 is recorded.
- [ ] Capture limitations and missing metadata are explicitly recorded.
- [ ] No credentials, payment data, customer data, or unrelated traffic are included.
- [ ] Derived artifacts reference the original raw artifact and have separate hashes.
- [ ] Decoder replay is offline and has no serial/network dispatch path.
- [ ] Observations are separated from hypotheses.
- [ ] A second reviewer has checked provenance and interpretation.
- [ ] Any proposed protocol claim is supported by supplier documentation or repeatable approved evidence.
- [ ] Hardware writes and physical release remain disabled.

## Evidence disposition

Choose one and record the reviewer/date:
- restricted: raw evidence retained in controlled storage; not approved for repository.
- redacted_fixture_candidate: a derived, non-sensitive fixture may be proposed for code review after independent inspection.
- rejected: provenance, authorization, completeness, or safety requirements were not met.

Repository inclusion requires a separate review of the proposed fixture to ensure it contains no secrets, customer data, or unsafe executable command material. Never commit raw captures by default.
