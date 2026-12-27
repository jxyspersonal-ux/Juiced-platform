# JUICED Hardware Investigation
## CH340 USB-to-Serial Adapter Identification

Date: 2026-12-27
Platform: Chromebook Linux (Crostini)

### Confirmed identification

- Manufacturer: QinHeng Electronics
- Adapter: CH340 USB-to-serial converter
- USB VID:PID: 1a86:7523
- USB revision: 0264
- Linux driver: ch341
- Serial device: /dev/ttyUSB0
- Stable device path: /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
- USB interface: 00
- USB interface class: Vendor Specific
- USB speed: Full Speed (12 Mbps)
- USB endpoints:
  - 0x82: Bulk IN
  - 0x02: Bulk OUT
  - 0x81: Interrupt IN
- Linux device major/minor: 188:0
- User is a member of dialout.

### Evidence

- lsusb identifies QinHeng Electronics CH340, 1a86:7523.
- lsusb -v reports one vendor-specific interface and three endpoints.
- lsusb -t reports driver ch341 at 12 Mbps.
- dmesg reports:
  ch341-uart converter detected
  ch341-uart converter now attached to ttyUSB0
- udevadm confirms device identity and stable symlinks.

### What this establishes

The Chromebook recognizes the CH340 USB-to-serial adapter and creates
/dev/ttyUSB0.

### What remains unverified

- Machine-side port electrical function and pinout.
- Whether the adapter connects to the TPH1008 controller.
- Signal voltage.
- Baud rate and serial framing.
- Controller response and protocol.
- Actual command, response, checksum, and acknowledgment formats.

### Safety restrictions

- No serial writes.
- No battery-release commands.
- No unverified serial reads.
- No production hardware activation.
- No invented protocol assumptions.
- Preserve genuine captures with timestamps, raw bytes, metadata,
  provenance, and SHA-256 before decoder development.

Status: USB adapter identified; controller communication unverified.
