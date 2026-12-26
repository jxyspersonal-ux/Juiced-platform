# JUICED Device Cloud API Integration

## Vendor interface implemented

The supplied Mini Device Operational Control API document specifies POST requests returning JSON, with common required fields AppID, SecretKey and did. The account-specific base URL is assigned after the TERMS account is provisioned.

Documented operation URL pattern:

```
{ACCOUNT_BASE_URL}/index.php?mod=controllers&act=mini_api_v2&opt={operation}
```

Implemented allowlisted operations:
- `query_confirm` — read battery/slot data.
- `sync_battery` — refresh inventory and telemetry.
- `popup_confirm_with_cable` — rent a battery by cable type and numeric order ID.

For `popup_confirm_with_cable`, cable values are 1 = Lightning, 2 = Micro-USB + Lightning, 3 = Type-C + Micro-USB + Lightning. The vendor requires more than 11 seconds between cable-rental calls; JUICED enforces a 12-second per-machine interval. Manual pop-up, unlock, lock-mode and reboot operations are excluded from customer rental flow.

The backend uses POST form fields and verifies HTTPS. Because the PDF does not explicitly define the request body encoding, live dispatch is blocked until the supplier confirms this exact serialization. The code=0 response means the instruction was accepted/forwarded; it is not proof that the battery was taken.

## Callback protocol

The vendor forwards device data to the configured Token URL. The document shows raw semicolon-separated key:value messages such as `ACT:heartbeat;...`, and requires JUICED to return the literal plain-text string `success` after handling a callback. The backend now parses JSON, form-encoded and raw key:value callbacks and returns that acknowledgement.

- Stable device identity is `DIDINFO`; do not rely on hardware-version-dependent STATIONID.
- `rent_confirm` with STATUS=1 means the battery was successfully taken.
- STATUS=0 is communication success only; it is not proof of dispense.
- STATUS=3, 7, 8, 30, 31 and 32 are exception states and must not start a rental.
- `return_back` confirms a successful battery return; `return_key` records an unsuccessful return.
- Heartbeat and login messages update machine connectivity.

The supplied document does not specify callback authentication. JUICED requires a shared callback bearer token as a safety control; the supplier must confirm that TERMS can send it, or agree on another authenticated/allowlisted callback mechanism before enabling the callback endpoint in production.

## Rental/payment state machine

1. JUICED creates a rental and stable numeric vendor ORDERID.
2. Stripe Terminal payment is processed; only a verified Stripe webhook marks payment succeeded.
3. After payment success, the backend may request `popup_confirm_with_cable`.
4. TERMS code=0 records request acceptance only.
5. Correlated callback `DIDINFO + ORDERID + STATUS=1` confirms dispense.
6. The rental timer starts only after both payment success and dispense confirmation.
7. `return_back` is correlated by DIDINFO and battery ID to close the active rental.

Unknown, duplicate or mismatched callbacks are recorded or rejected without starting a rental. An ambiguous timeout must be reconciled against station inventory before any manual retry.

## Required vendor confirmation before live use

1. Production/test HTTPS base URLs and account AppID/SecretKey.
2. Confirmation that POST form encoding is correct for this account.
3. Callback Token URL setup and supported callback authentication (header, signature, source IP allowlist or equivalent).
4. Exact TS58 firmware support for `popup_confirm_with_cable`, `return_back`, and `return_key`.
5. Test station procedure and behavior for timeouts, duplicate order IDs, stuck orders and fault statuses.
6. Battery ID and slot fields present on both rent and return callbacks.

## Security and safety

Keep vendor secrets server-side. Do not put them in the Android APK or dashboard. Live commands are disabled unless the HTTPS endpoint, credentials, request serialization and callback authentication are explicitly configured and verified. Payment confirmation never directly toggles cabinet power; only the separately correlated station callback can confirm dispense.
