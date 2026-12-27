# JUICED smart power-bank timed access specification

## Objective
A JUICED rental bank supplies normal USB-A / USB-C charging during a paid rental, then disables customer-facing output at the server-authoritative expiry time. The bank must not become unusable for safety-critical battery management or charging back at the dock.

## Required architecture
1. **Bank controller:** MCU with a real-time clock or monotonic timer, secure unique bank ID, battery fuel gauge, temperature/current/voltage sensing, and firmware-controlled output-enable path.
2. **Output switching:** properly rated load switches / MOSFET power path designed by the bank manufacturer for the maximum USB-A and USB-C PD current and voltage. Never add an improvised inline cut-off to an existing bank.
3. **Rental authorization:** kiosk/backend sends a signed rental authorization containing bank ID, rental ID, activation time, duration, expiry, and a unique nonce. Bank verifies it and stores the deadline locally.
4. **Local enforcement:** bank turns customer output off at expiry using its own clock. This is essential: Bluetooth, cellular, Wi-Fi, and the kiosk must not be required to remain connected at the expiry moment.
5. **Dock behavior:** dock detects returned bank, stops rental enforcement, permits safe recharge, and reports return / battery health. Customer output remains disabled while docked if required by the electrical design.
6. **Acknowledgements:** report authorization accepted, output enabled, output disabled, returned/docked, battery %, temperature/fault state. “Command received” is not proof that output physically changed.
7. **Recovery:** signed, authenticated extension or refund/override policy; bounded clock drift; safe behavior after reset, depleted bank, firmware crash, or clock tampering. Fail closed for customer output if authorization is invalid, but preserve battery protection and safe dock charging.

## Expiry policy
- Rental time starts only after the bank is physically dispensed and confirms output authorization / activation.
- Backend computes the canonical expiry timestamp.
- Bank stores and enforces the deadline locally; backend also tracks it and raises an overdue event.
- At expiry, bank disables customer output and sends a signed/identified completion event when connectivity returns.
- If the bank cannot confirm output-off, backend status is `expired_pending_cutoff`, not `expired`.
- A payment receipt, kiosk screen timer, or server-side status change alone does not disable power output.

## Existing equipment assessment
The current JUICED cabinets/tablets have not been shown to expose a bank-side output-control protocol. Their Android tablet model and cabinet power rating do not establish that the portable chargers can be remotely disabled. Existing banks should be treated as ordinary power banks until the exact bank model, controller, firmware interface, and electrical design are verified.

## Acceptable implementation paths
- **Preferred:** source a purpose-built smart rental power bank with documented independent firmware/API or local BLE interface and a confirmed output-disable command.
- **Custom OEM:** commission the manufacturer to build the MCU-controlled power path and JUICED firmware/command protocol into the bank from the factory.
- **Not acceptable:** guessing commands, opening sealed battery packs, modifying cell wiring, or inserting an unverified USB-C/PD interrupter into customer hardware.

## Bench acceptance tests
- Verify output off/on across USB-A and every supported USB-C PD profile using an electronic load and protocol analyzer.
- Confirm local expiry works with all network links disconnected.
- Confirm clock reset, low battery, thermal fault, MCU reset, and interrupted firmware update do not defeat battery safety protections.
- Verify output-off acknowledgement electrically, not just from a software response.
- Verify dock return detection, recharge behavior, and no unexpected output while docked.
- Run repeated cycles and thermal tests before field deployment.
