# JUICED Documentation

This directory contains the platform architecture, API contracts, deployment procedures, payment integration notes, and verified kiosk hardware specifications.

## Required engineering safeguards
- A verified Stripe webhook/backend state is authoritative for payment completion.
- Never release a power bank based only on a kiosk-side payment callback.
- Keep battery-release control disabled until the kiosk controller protocol is documented and tested.
- Validate Android ABI and Stripe Terminal reader compatibility on the actual TS58 kiosk before production rollout.
- Never commit API keys, secrets, private certificates, or customer payment data.
