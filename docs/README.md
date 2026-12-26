# JUICED Documentation

## Current engineering references

- [Project status](PROJECT_STATUS.md) — verified CI results, implemented modules, and release gates.
- [Device API integration notes](DEVICE_API_INTEGRATION.md) — vendor TERMS/Coolink control API, station callbacks, status codes, and safety requirements.

## Integration boundaries

- Stripe Terminal handles card-present payment collection.
- The vendor TERMS API controls and reports station operations.
- JUICED's backend must correlate a confirmed payment with a confirmed device dispense before activating a rental.
- A vendor API acceptance response is not proof that a battery was physically dispensed.
- A verified Stripe webhook/backend state is authoritative for payment completion.
- Keep physical battery-release control disabled until the cabinet protocol and acknowledgements are verified on the actual TS58 hardware.

## Security requirements

- Keep Stripe secrets, vendor AppID/SecretKey, device tokens, and signing keys server-side.
- Never commit private credentials, customer records, or payment data.
- Validate Android ABI and Stripe Terminal reader compatibility on the actual TS58 kiosk before production rollout.
