# JUICED hardware integration gate

The machine-control adapter is intentionally disabled. Do not send commands to a live kiosk until each item below is verified from documentation or a safe bench test.

## Evidence required
1. Controller-board manufacturer, exact model/revision, and interface pinout.
2. Supported transport (for example USB serial, UART, Ethernet, or documented local network protocol) and electrical levels.
3. Command format for slot status, unlock/release, lock, and return detection.
4. Acknowledgement semantics distinguishing command accepted from physical action completed.
5. Slot numbering and battery identity mapping.
6. Failure behavior, timeout/retry behavior, and safe state after power/network loss.
7. A test fixture or spare controller so discovery does not risk either production kiosk.

## Safety rules
- Do not probe unknown pins or apply voltage to unidentified ports.
- Do not factory-reset or uninstall the supplier app on production kiosks during protocol discovery.
- Do not infer a controller protocol from the Android tablet model.
- Payment success alone must never trigger an unverified physical command.
- Keep the default adapter disabled until the evidence is complete and a controlled test passes.

## Current known tablet facts
The Android terminal is reported as a ZC-H133M, Allwinner A133, Android 10, 2 GB RAM, 16 GB storage. These identify the Android host, not the separate battery-slot controller or its command interface.
