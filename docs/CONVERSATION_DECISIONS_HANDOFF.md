# JUICED Conversation Decisions and Product Context

This file preserves project decisions and historical context recovered from prior JUICED conversations. It is a structured handoff summary, not a verbatim export of every chat.

## Business and product
- Brand: JUICED — portable power-bank rental stations with tap-to-pay/card-present, Apple Pay/Google Pay through supported payment flows, and QR/payment options where configured.
- Initial purchase recorded in project history: two machines, two stands, and five spare batteries for approximately $1,320.
- Initial placement: one machine in a break-room location; a second placement was still being sourced.
- Commercial model discussed: pay the host location 15% of each sale after Stripe processing fees. Reconfirm contract terms before activation.
- Intended charging experience: rental power banks plus an optional 3-in-1 charging cable feature (Lightning, USB-C, Micro-USB) and branded tabletop tent units.
- Visual identity: black/white with electric/neon green accents; JUICED lightning mark. Screen advertising should loop until customer interaction.
- Rental pricing ideas discussed at different stages:
  - Earlier schedule: 30 minutes $6, 1 hour $9, 2 hours $15, all day $30.
  - Local backend MVP configuration documented in prior work: 30 minutes $6, 1 hour $9, 2 hours $15, 24 hours $25.
  - Competitive research proposal: $2.99 first hour, $1.99 per additional 30 minutes, $5.49 for 2 hours, $7.49 for 3 hours, $9.99 daily cap.
  - These are historical alternatives, not a final approved live tariff. Confirm one schedule and rental-expiry/overage rules before a location pilot.
- Pricing goal includes timed charger shutoff/expiry; actual battery disable behavior has not been established by supplier evidence.

## Hardware and integrations
- Main station referenced throughout engineering: TS58 Android kiosk, Android 10, 32-bit ARM target.
- Stripe Reader M2 is the intended physical card-present reader for the JUICED Android app; actual pairing/collection on the TS58 is not yet verified.
- Stripe sandbox integration is present in code. Test secrets, webhook signing secret, Terminal Location and station-bound device credential must be provisioned securely; never place secrets in the APK or repository.
- Supplier software/APK investigation found vendor cloud and serial-service references. JUICED is designed to own its backend and event correlation rather than blindly treating supplier API acceptance as proof of a physical battery release.
- Vendor TERMS API documentation indicates HTTPS POST operations and callbacks, but account endpoint, exact POST encoding, callback authentication, firmware support and physical behavior need supplier confirmation.
- A vendor response code indicating acceptance/forwarding is not proof that a battery was dispensed. Rental time must start only after verified payment plus correlated physical dispense confirmation.
- Supplier APK includes a configured SeriesService port /dev/ttyS7 at 115200; this is not proof of controller wiring. Candidate UART paths and the BW command format remain unverified.

## Engineering principles and user constraints
- Keep building in parallel rather than waiting on external supplier responses where independent work is possible.
- Report what completed, what comes next, and what remains after meaningful milestones.
- Do not invent serial framing, checksum vectors, command semantics, port mapping, or physical behavior from incomplete evidence.
- Preserve raw hardware bytes and provenance for later offline replay and protocol validation.
- No physical serial writes, no battery release, no live Stripe charges, and no production deployment until explicit safety gates pass.
- Ensure lost acknowledgements and uncertain releases cannot cause duplicate physical release.
- Keep the hardware-release master gate false and vendor live dispatch disabled until supplier authorization and physical verification.

## Current status pointer
See:
- docs/HANDOFF_2026-12-27_EVENING.md
- docs/TS58_CAPTURE_VALIDATION_PLAN.md
- docs/PROJECT_STATUS.md
- docs/DEVICE_API_INTEGRATION.md

Historical pricing and commercial terms are retained as discussion context only; they require final approval before the location pilot.
