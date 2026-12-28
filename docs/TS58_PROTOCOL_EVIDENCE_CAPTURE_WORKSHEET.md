# TS58 Protocol Evidence Capture Worksheet

**Purpose:** Preserve supplier-approved observations so future protocol analysis is reproducible.  
**Classification:** Engineering evidence record — not an operating procedure for sending commands.  
**Default state:** Offline/read-only. Hardware writes, live dispatch, and battery release remain prohibited.

> Do not use this worksheet to discover or guess protocol details. It records evidence that has already been obtained through an explicitly authorized process.

## 1. Capture authorization

- Capture ID:
- Supplier / authorized contact:
- Written authorization reference and date:
- Scope explicitly authorized:
- Scope explicitly excluded:
- JUICED owner approving the capture:
- Technical operator:
- Independent reviewer:
- Approval status: NOT APPROVED / APPROVED FOR READ-ONLY CAPTURE / REJECTED

**Stop condition:** If authorization does not clearly cover the exact device, capture method, and read-only activity, do not connect to or interact with the hardware.

## 2. Device and software provenance

- Physical device model and label:
- Device serial / asset identifier (store privately; do not publish if sensitive):
- Android version:
- Hardware revision, if visibly documented:
- Supplier application name and version:
- APK source / supplier delivery reference:
- APK SHA-256:
- Installed package identifier:
- Device state before capture:
- Network state and whether supplier cloud communication was disabled or simply not used:
- Other attached peripherals:
- Photos or inventory record reference (stored in approved private location):

Do not infer a controller port, electrical pinout, UART settings, or hardware function from a filename, APK clue, or device model alone.

## 3. Capture environment and method

- Capture ID:
- Date/time start (ISO 8601 with timezone):
- Date/time end (ISO 8601 with timezone):
- Host computer / OS:
- Capture tool and exact version:
- Capture method and connection path:
- Interface/port identifier as observed (not interpreted):
- Direction labeling method:
- Timestamp source and precision:
- Clock synchronization status:
- Raw output format:
- Any buffering, filtering, decoding, or transformations applied:
- Operator notes:

**Raw evidence rule:** Preserve the original byte stream exactly. If a tool produces a transformed export, retain it as a separate derived artifact and document the transformation. Never overwrite the original.

## 4. Raw artifact manifest

Create one row for every artifact. Keep artifacts in the approved private evidence store; do not commit credentials, proprietary secrets, customer data, or unredacted sensitive identifiers.

| Artifact ID | Filename / private reference | Format | Byte size | SHA-256 | Original or derived | Notes |
|---|---|---|---:|---|---|---|
| | | | | | | |

For each raw record, preserve where available:
- Monotonic or wall-clock timestamp, clearly identified.
- Receive/transmit direction, only when independently observable.
- Raw bytes in exact order.
- Capture offset/sequence number.
- Interface metadata.
- Gaps, truncation, dropped-byte indicators, and capture-tool warnings.

If direction, timing, or completeness cannot be established, mark it UNKNOWN rather than filling it in.

## 5. Observation ledger

Keep observations separate from interpretation.

| Observation ID | Artifact / byte range | Direct observation | Evidence class | Confidence | Reviewer |
|---|---|---|---|---|---|
| | | | OBSERVED / SUPPLIER-STATED / APK-ANALYSIS / HYPOTHESIS / UNKNOWN | | |

Rules:
- **OBSERVED** means directly visible in the preserved capture.
- **SUPPLIER-STATED** means explicitly stated by an authorized supplier contact; include the source reference.
- **APK-ANALYSIS** means derived from static/dynamic analysis of a specified APK; include the APK hash and method.
- **HYPOTHESIS** is an interpretation awaiting independent confirmation.
- **UNKNOWN** means evidence is insufficient.

Never promote a hypothesis to an observed fact because a decoder happens to accept it.

## 6. Decoder replay record

Complete this section for each decoder version and each fixture replay.

- Decoder source commit:
- Decoder version/build:
- Fixture IDs and SHA-256 values:
- Replay command or test name:
- Expected result and the source establishing that expectation:
- Actual result:
- Bytes consumed:
- Bytes rejected or left unparsed:
- Checksum/framing validation status: VERIFIED / FAILED / NOT IMPLEMENTED / UNKNOWN
- Any assumptions used:
- Test result and CI run reference:
- Reviewer and review date:

A successful parse is not proof that the frame is authentic, complete, correctly interpreted, or safe to execute. Do not add invented framing, checksum, command, slot, or acknowledgement rules to make a fixture pass.

## 7. Integrity and chain of custody

- [ ] Original capture stored in approved private evidence storage.
- [ ] SHA-256 calculated from the original artifact.
- [ ] Artifact is read-only / immutable after intake.
- [ ] Any redacted copy has a separate filename and hash; original retained.
- [ ] Capture metadata and authorization reference are attached.
- [ ] Transfer history and recipients are recorded.
- [ ] Reviewer independently recalculated or verified artifact hashes.
- [ ] No tokens, keys, passwords, or extracted supplier secrets are present in shared artifacts.
- [ ] No customer personal data or payment data is present.

## 8. Rejection criteria

Reject or quarantine the evidence if any of the following apply:
- No written authorization for the specific capture activity.
- Raw bytes are missing, edited, normalized, or reconstructed.
- Artifact hash does not match the manifest.
- Capture timestamps or direction are asserted without a reliable basis.
- Device/APK identity or source provenance is unknown.
- A purported protocol rule is based only on a guess or a single unexplained sample.
- Sensitive credentials or customer data are exposed.
- Evidence was produced by a command or physical action outside the approved scope.

Record the reason; do not silently repair or replace rejected evidence.

## 9. Hardware safety boundary

This worksheet does not authorize:
- Opening or modifying the sealed station.
- Connecting to an unverified controller port.
- Sending serial bytes, test commands, or write commands.
- Triggering dispense, return, reset, or power-control actions.
- Enabling hardware dispatch in software or configuration.
- Live payment processing or production deployment.

Any future physical test requires a separate written test plan, supplier approval, verified port and electrical interface, explicit owner authorization, rollback/stop procedure, and independent review. Until then, keep the workflow offline and read-only.

## 10. Review and disposition

- Evidence disposition: ACCEPTED FOR ANALYSIS / QUARANTINED / REJECTED
- Accepted artifact IDs:
- Outstanding unknowns:
- Claims that remain unverified:
- Permitted next analysis step:
- Prohibited next steps:
- Technical reviewer sign-off:
- Owner sign-off:
- Date/time:

**Final rule:** No fixture or decoder result alone authorizes hardware dispatch. Physical command execution remains a separate release gate.
