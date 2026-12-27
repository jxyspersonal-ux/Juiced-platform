# JUICED update — pricing and battery visibility

## Included
- Newly registered machines receive the standard rental packages: 15 min / $3, 30 min / $6, 60 min / $8, and 24 hours / $20.
- Existing machines receive missing standard-duration packages during startup without overwriting a price already saved for that duration.
- Admin pricing rows now include Edit and Delete. Deleting a price already referenced by a quote archives it instead of breaking rental history.
- The kiosk fetches pricing without browser cache and the API sends no-store headers.
- Inventory supports battery percentage, battery health percentage/status, and charging status telemetry fields.
- Available inventory shows that eject is not yet enabled; rented/in-use banks are clearly marked and do not show an eject control.

## Important hardware boundary
Battery health and charging status only display when the physical controller reports those values through the heartbeat API. Existing supplier machine telemetry has not yet been verified against this independent backend. Remote ejection remains disabled until the exact controller protocol and safe command acknowledgement are verified. No command is sent to a physical machine by this update.

## Upgrade
Keep your existing `juiced.sqlite3` file. Replace the application files with this update, then restart the local server. The startup migration adds the battery telemetry columns and seeds missing default rental durations. Do not delete the database.


## Additional operations upgrade
- Added battery-health summary endpoint and dashboard alerts for low charge, low reported health, stale telemetry, and unknown readings.
- Stale means no report or last report older than 10 minutes.
- Kept telemetry explicitly marked unverified; no physical command is sent.
- Simplified network performance reporting to all-time live totals, without date inputs.
- Broadened the campaign file picker to image and video MIME families so mobile photo-library pickers can offer compatible media where supported by the browser/OS.
