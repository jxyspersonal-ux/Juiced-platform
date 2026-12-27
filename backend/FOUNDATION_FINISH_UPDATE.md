# JUICED software foundation update

## Verified in this update
- Python backend modules compile successfully.
- Dashboard and kiosk JavaScript pass Node syntax checks.
- Full automated test suite: 54 tests passed in the local validation run.
- Demo seed pricing now matches the JUICED defaults: 15 min $3, 30 min $6, 1 hour $8, 24 hours $20. Existing saved prices are not overwritten.

## Changes made
- Removed a duplicated kiosk-ad GET route from the backend.
- Kiosk pricing and machine lookup requests explicitly bypass browser cache.
- Kiosk verifies the server-side quote against the displayed amount and currency before showing the price as verified.
- Kiosk ignores stale quote responses if the customer changes their selection while a request is in flight.
- Kiosk clearly identifies payment and physical release as not connected; it does not imply that a customer can pay or receive a bank yet.
- Dashboard no longer rebuilds the ad machine checkbox list every 15 seconds, so a user's current targeting selections are not cleared during automatic refresh.

## Still intentionally not live
- Stripe payment intent creation and live webhook integration.
- Physical battery release/ejection, machine control, and return confirmation.
- Trusted hardware telemetry and production cloud deployment.

Hardware control remains disabled. No machine commands are sent by this software update.
