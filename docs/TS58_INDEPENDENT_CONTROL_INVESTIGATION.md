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


## Confirmed serial configuration and protocol details from method bodies

- SeriesService.onStartCommand invokes cmdconnect1.
- SeriesService.cmdconnect1 passes /dev/ttyS7 and 115200 to TaskSeries1.connect.
- TaskSeries1 stores the configured port and baud rate, applies them to SerialControl, and opens the serial helper.
- This confirms the vendor SeriesService configuration, but not yet that this port is physically wired to the battery-slot controller on this specific TS58.
- Additional APK candidate paths include /dev/ttyS1, /dev/ttyHS2, /dev/ttyBBposUart, /dev/ttyHSL0, /dev/ttyMT0 through /dev/ttyMT3, and /dev/ttyST0. The app now inventories all of them without opening them.

DEX method inspection of PublicStatic.sendCmdS and DirectSendCmdS confirms:

- Authenticated frame envelope: {commandId@payload<checksum>}.
- Checksum input is payload concatenated directly with the value returned by getSecret().
- Crc16.getCRC starts at 0xFFFF, uses the reflected 0xA001 polynomial for eight bit steps per byte, and formats the result with %04x. This is CRC-16/MODBUS.
- DirectSendCmdS uses the brace/at envelope without a checksum.
- Numeric command IDs and payload semantics are not yet mapped to verified physical actions.

## JUICED local driver and payment reconciliation

- Android Ts58ProtocolCodec implements the recovered CRC-16/MODBUS and both observed frame encodings.
- Ts58HardwareDriver requires an injected transport, a provisioned station secret, and an explicit verified-command allowlist. The default allowlist is empty, so physical writes are disabled until a command ID is verified.
- The Android API client supports polling a JUICED-owned local hardware queue and posting normalized hardware events.
- Backend local mode is opt-in via JUICED_LOCAL_HARDWARE_ENABLED=true; it is false by default. In local mode, the dispense outbox uses a high-level release_slot command and does not call supplier HTTPS. A verified slot number is required.
- Dispense confirmation requires a registered station, successful Stripe payment, a recorded dispense request, and a matching delivered local command.
- Battery returns are correlated to the same station, rental, and battery ID. Hardware event IDs are idempotent and persisted in device_events.
- The rental's payment_intent_id remains tied to Stripe's signed webhook; rental activation requires both successful payment and verified local dispense confirmation.
- The protocol codec and backend event path are implemented, but a real serial-port opener, verified command IDs, slot/battery command semantics, and physical TS58 test remain pending.


## Recovered battery-workflow message path

Additional method-level DEX tracing identifies the vendor's BW serial workflow:

- PublicStatic.offerBWOrder stores non-empty order strings in a queue, avoids duplicate entries, and caps the queue at 100 items.
- MqttCenter.lambda$resendBWToSeries$1 peeks the queue and constructs a payload in the form BW,<epoch-seconds>,<queued-order>,.
- That payload is sent through PublicStatic.sendCmdS with numeric command identifier 0, so the authenticated serial frame uses the recovered CRC envelope and station secret.
- MqttCenter schedules the resend task with a 3000 ms delay. The BW response path is parsed by seriesData, invokes the BW handler, and calls finishBWFromQueue to remove completed queue entries.
- The exact queued-order field schema, controller-side action semantics, and acknowledgement-to-physical-slot mapping are not yet established. The JUICED driver includes the payload builder but still refuses transmission unless command ID 0 is explicitly allowlisted for a verified station profile.


## Protocol credential note

The vendor PublicStatic.getSecret method derives its value from a static SECRET_ENC byte array embedded in the APK. The JUICED implementation does not copy or print that value. The actual controller authentication requirement must be verified for this station; production should use an authorized per-station credential and must not rely on a shared embedded vendor key.


### BW order-token extraction

SocketService.handleReciveData splits the incoming message on commas and passes element index 2 (the third comma-separated field) to PublicStatic.offerBWOrder when processing a BW message. That queued token is later inserted unchanged into the serial payload BW,<epoch-seconds>,<queued-order>,. The token is treated as opaque by the recovered queue code; its internal format and how the controller maps it to a battery slot remain unknown.


## Separate socket and serial receive paths

SeriesService registers TaskSeries1's serial receive callback and forwards received data into MqttCenter.seriesData, where BW-family responses are handled and queued orders are completed. SocketService.handleReciveData is a separate socket-message parser with its own CRC validation and command dispatch. Its message slicing must not be assumed to be the serial receive framing. The JUICED codec currently implements only the send frame recovered directly from PublicStatic.sendCmdS/DirectSendCmdS; serial receive framing still needs to be validated against actual TS58 traffic.


## Physical TS58 evidence update — 2026-12-27

The owner supplied the JUICED local diagnostic output from the actual ZC-H133M / Allwinner TS58 (Android 10, SDK 29, ABIs armeabi-v7a and armeabi). It reports:

- `/dev/ttyS7`: exists, app-visible read/write metadata true, length 0.
- `/dev/ttyS1`: exists, app-visible read/write metadata true, length 0.
- `/dev` exists and is readable.
- `libserial_port.so` is not bundled in the JUICED APK.

Interpretation:
- The vendor APK's decompiled `SeriesService.cmdconnect1` configuration explicitly selects `/dev/ttyS7` at 115200 baud. This makes ttyS7 the primary vendor-configured UART candidate for this model/application.
- The diagnostic's `canRead`/`canWrite` values are Android File metadata checks only. They do not prove that an open() succeeds, that the UART is connected to the battery controller, or that data can be received.
- ttyS1 remains a secondary candidate because it appears in vendor APK artifacts, but there is no equivalent evidence that SeriesService uses it as its primary port.
- The app screen confirms the local metadata-only test does not need a payment-device token. It does not test serial I/O.

## Controlled read-only serial test gate

Do not probe ttyS7 while the supplier's SeriesService is running: two readers can contend for the same UART and consume or disrupt the vendor process's response stream. The first physical I/O test must be scheduled with the supplier service stopped or with supplier confirmation that the port is released.

Test sequence, in order:
1. Confirm the vendor app/service is stopped and the station is idle; do not trigger a rental, unlock, dispense, reboot, or firmware action.
2. Attempt a nonblocking, read-only open of `/dev/ttyS7` (`O_RDONLY | O_NOCTTY | O_NONBLOCK`). The current implementation does not request an exclusive TTY lock; therefore the supplier service must already be stopped and UART ownership confirmed before opening. Do not request write access, toggle modem-control lines, transmit bytes, or change permissions.
3. If the open fails, record errno and stop; do not try alternate paths as root or alter SELinux/device-node permissions.
4. If the open succeeds, inspect the existing termios settings only. The current native transport refuses capture unless the port is already configured for 115200 8-N-1 and byte-preserving mode. It must not call `tcsetattr`, force raw mode, or otherwise change UART settings. Only after this check succeeds may it poll for a short bounded interval and capture received bytes with timestamps and a strict byte cap.
5. Close the descriptor immediately. Repeat on ttyS1 only as a separately authorized comparison after ttyS7 is closed.
6. A quiet port is an inconclusive result, not a failed port. A valid frame must pass the recovered CRC/framing checks and be correlated with an independently observed, harmless station status change before assigning the UART to the battery controller.

Implementation gate:
- JUICED has a receive-only native opener that validates existing termios settings without changing them, plus a CRC-16/MODBUS send-frame encoder and a fail-closed write driver. It has no validated serial receive decoder.
- Do not enable command ID 0 / BW transmission. Although the vendor APK queues `BW,<epoch-seconds>,<opaque-order-token>,` under command ID 0, the token schema and physical slot effect remain unknown.
- No payment, rental activation, or dispense event may be inferred from serial bytes alone. Keep the existing Stripe webhook + correlated station event state machine as the only activation authority.


## JUICED receive-only UART transport implementation — 2026-12-27

- Added `Ts58ReadOnlySerialTransport` for the vendor-configured primary path `/dev/ttyS7`.
- Opens with `O_RDONLY | O_NOCTTY | O_NONBLOCK`; inspects existing termios and refuses unless it is already byte-preserving 115200 baud, 8 data bits, no parity, one stop bit. It does not call `tcsetattr` or change UART settings. It exposes only a bounded receive capture (maximum 512 bytes) and close; it has no write API and does not toggle modem-control lines or request root.
- This implementation is not yet a verified live controller session. The successful prior open-only test established OS permission, not port ownership or controller identity. Do not run this receive transport while supplier service ownership is uncertain; receive-only access can still consume bytes from a shared UART.
- The outbound envelope `{commandId@payload<crc>}`, CRC-16/MODBUS algorithm, and secret concatenation are recovered from vendor method bodies. However, incoming serial frame boundaries, checksum coverage/placement, encoding, and acknowledgement schema remain unverified. SocketService CRC parsing is a distinct socket path and is not reused as serial framing.
- No receive decoder accepts or trusts frames yet. No hardware command allowlist is enabled; no serial write transport is connected. The BW command ID 0 remains blocked. Serial input alone cannot activate rentals or dispense batteries.
- Next verification requires a supplier-approved quiet window and a harmless, independently observed controller status message. Captured bytes must be retained as raw evidence first; only then can exact framing/checksum handling be established without guessing.


## Supplier APK native UART implementation review — 2026-12-28

### Artifact provenance

- Reviewed upload: `ChargerPos.BS.T.26.09.1.apk(2).zip` (ZIP containing the APK/Dex/native-library payloads).
- SHA-256 of the exact uploaded ZIP: `d3ecbfbece1a023b37fe3d9ca20761498b953dcc8d163586a44b6fd0c4648a40`.
- Static inspection only. The APK was not installed, launched, connected to a station, or allowed to contact supplier services.

### Native serial library finding

The ARM64 `lib/arm64-v8a/libserial_port.so` exports `Java_android_1serialport_1api_SerialPort_open` and `..._close`. Disassembly of the exported open function shows that it:

1. Resolves the requested baud rate through its native baud-rate lookup.
2. Obtains the path string from the Java caller.
3. ORs the caller-supplied open flags with `0x2` before calling the fortified POSIX open entry point. On Linux/Android, `0x2` is `O_RDWR`; the native routine therefore requests read/write access even if the caller supplied a read-only flag.
4. Calls `tcgetattr`, `cfmakeraw`, `cfsetispeed`, `cfsetospeed`, and `tcsetattr` before returning the Java file-descriptor wrapper.

**Safety consequence:** this supplier JNI library is not a read-only access probe. It requests a write-capable descriptor and changes the existing TTY configuration. JUICED must not reuse or invoke this library for passive evidence capture. The independent JUICED transport must remain separate, use `O_RDONLY`, inspect existing termios only, never call `tcsetattr`, and never transmit bytes.

### Port-evidence boundary

The uploaded DEX payload contains the `TaskSeries1` / `SeriesService` class-name strings and `/dev/ttyS7`; it also contains `/dev/ttyS1` and supplier/Stripe-related serial-port references. The existing method-body review on this branch records `SeriesService.cmdconnect1` configuring `/dev/ttyS7` at 115200 baud. This is evidence of the vendor application's configured software path, not proof that the node is physically wired to the battery controller on the user's TS58. The `/dev/ttyS1` log strings likewise remain a separate candidate and must not be treated as the controller mapping.

No physical port was opened or probed during this review. No supplier secret, credential, or command payload was extracted for operational use. The controller mapping, inbound serial framing, acknowledgement semantics, and physical slot action remain unverified; all hardware writes and dispatch remain disabled.
