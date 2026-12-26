# TS58 independent-control investigation

## Evidence recovered from the supplied vendor APK

Artifact: `ChargerPos.BS.T.26.09.1.apk.zip`, package previously identified as `com.mini.chargerPos`.

DEX inspection (classes2.dex) identifies:

- `com.mini.chargerPos.Task.TaskSeries1`
  - `OpenComPort` delegates to `android_serialport_api.SerialHelper.open()`.
  - `setPort` and `setBaudrate` configure the serial helper.
  - `sendTxt` delegates to `TaskSeries1$SerialControl.sendTxt()`.
  - `connect` constructs `TaskSeries1$SerialControl`, applies port and baud settings, then opens the serial connection.
- `com.mini.chargerPos.PublicStatic.DirectSendCmdS`
  - Builds a text frame containing braces and an `@` separator, then sends it through `TaskSeries1.sendTxt()`.
- `com.mini.chargerPos.util.Crc16`
  - Provides `checkCRC` and `getCRC`; `getCRC` formats a 4-character hexadecimal value using `%04x`.
- `com.mini.chargerPos.service.SocketService.handleReciveData`
  - Validates incoming messages with CRC16 and dispatches command families including `FB`, `FA`, `CN`, `CM`, `CUSTOM`, `RS`, `FL`, `EQ`, `CS`, `CQ`, `BW`, and `BR`.
- `com.mini.chargerPos.Task.MqttCenter`
  - Uses Paho MQTT and contains Coolink broker defaults. The broker credentials/configuration are read from local files; these defaults do not prove that the station can be pointed at a JUICED-owned broker.

The APK also contains `libserial_port.so`. Its JNI exports open and close functions and its native implementation calls POSIX `open()`, `tcgetattr()`, `cfmakeraw()`, `cfsetispeed()`, `cfsetospeed()`, and `tcsetattr()`. This confirms a serial-port implementation exists, but does not identify the physical wiring or prove that `/dev/ttyS1` is the battery controller.

## Important limits

1. `/dev/ttyS1` appears in the APK and the log strings show attempts at 115200 baud. It is a candidate, not a verified battery-controller port.
2. `TaskSeries1` is a serial transport. The exact configured port/baud values and command-to-slot mapping have not yet been established from the current extraction.
3. The frame wrapper and CRC16 existence are established, but the complete frame layout, checksum coverage, byte order, and controller command semantics are not yet confirmed.
4. MQTT broker strings and command families are evidence of the vendor application's messaging subsystem, not proof that local serial commands can replace TERMS for every station operation.
5. No serial bytes are transmitted by the JUICED diagnostic module. It only checks Android-visible path metadata and reports it to the authenticated JUICED backend.

## Safe next test

Run the read-only Android serial-path diagnostic on the actual TS58. Check whether `/dev/ttyS1` exists and whether the JUICED app UID can read/write it. Do not open the port or send bytes during this first test; the vendor service may already own it, and Android SELinux/device permissions may block access.

If the path is not visible or accessible, the next route is an authorized Android service/firmware interface or vendor-approved access to the internal controller—not blind network scanning or guessed serial commands.

## Current implementation status

- APK static evidence report: completed.
- Android read-only serial-path diagnostic: added.
- Backend authenticated diagnostic ingestion: planned/being implemented.
- Exact serial command decoder and controller mapping: blocked on read-only device evidence and complete DEX method extraction.
- Serial read-only communication: not yet attempted.
- Battery dispense/return over independent transport: deliberately disabled until protocol and controller are verified.

## Additional serial protocol details recovered

Further DEX method-reference inspection establishes the following call chain:

- `TaskSeries1.connect` creates `TaskSeries1$SerialControl`, applies the configured port and baud rate, and calls `OpenComPort`.
- `TaskSeries1$SerialControl` extends/uses `android_serialport_api.SerialHelper`; its receive callback forwards received data to the parent task.
- `PublicStatic.sendCmdS` appends the app's secret to the payload before calling `Crc16.getCRC`, then constructs a brace-delimited frame with an `@` separator and the CRC value before sending it via `TaskSeries1.sendTxt`.
- The CRC formatter uses `%04x`, so the checksum is represented as four hexadecimal characters.
- `PublicStatic.DirectSendCmdS` is another direct serial send path that constructs a brace/at-delimited frame.
- `SocketService.handleReciveData` checks incoming CRC and then dispatches message prefixes. `PublicStatic.getDataRsRecv` parses semicolon-delimited key/value fields.

This is enough to document a probable frame envelope, but not enough to transmit commands safely. The exact CRC16 polynomial/initialization, whether the secret is appended with a separator, the exact byte encoding, terminator behavior, port selection, and each command's physical effect still need precise confirmation.

## JUICED code added on the investigation branch

- `Ts58SerialDiagnostics.kt`: checks `/dev/ttyS1` metadata only. It does not open the port or send bytes.
- `POST /api/v1/device/hardware/serial-diagnostics`: accepts the report only with the device bearer token, only when probe mode is `metadata_only_no_open_no_write`, and persists it as a device event.
- `GET /api/v1/admin/hardware/serial-diagnostics`: owner-authenticated retrieval of the latest reports.
- Backend tests cover authentication, idempotency, persistence, owner retrieval, and rejection of active probe modes.

The Android UI includes a button to collect and upload the read-only report. A TS58 run is still required; CI compilation alone does not prove access to the device node on the physical Android board.

## Diagnostic endpoint hardening and identity limitation

The ingestion endpoint caps diagnostic JSON at 16 KB and accepts only the currently investigated `/dev/ttyS1` candidate path. Backend tests verify that oversized payloads and unexpected paths are rejected.

Current device authentication uses the configured shared `JUICED_DEVICE_TOKEN`. Therefore, the submitted station DID is an asserted identifier, not cryptographic proof of a particular physical station. Before production rollout, provision per-station credentials or signed device identities and bind each credential to its registered station record.
