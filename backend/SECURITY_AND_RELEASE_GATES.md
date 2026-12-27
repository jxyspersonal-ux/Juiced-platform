# JUICED security and release gates

This repository is a local development prototype, not a production payment or machine-control system.

## Implemented in the current prototype
- Admin API bearer-token gate when `JUICED_ADMIN_TOKEN` is configured.
- Loopback-only admin access when no token is configured; public binds are refused without a 32-character token.
- Session-only token entry in the owner dashboard.
- HMAC verification and amount/currency matching for the local development payment simulator.
- Rental quote expiry, single-use quotes, and idempotency-key request binding.
- Disabled hardware adapter; no physical command is emitted.

## Still required before production
1. Individual user identities, password reset/MFA, role-based permissions, account lifecycle, and auditable session revocation.
2. HTTPS termination, secure cookie/session strategy, CSRF protections for browser-authenticated writes, rate limits, security headers, secret rotation, backups, and monitoring.
3. Real Stripe Terminal integration using the account's approved reader/location/connection flow, server-side secret storage, webhook signature verification against raw request bytes, payment/refund reconciliation, and end-to-end test mode.
4. Customer privacy/retention rules, consent language, receipts, dispute/refund workflows, and legal review of rental/late-fee terms.
5. Controller manufacturer/model/revision, safe electrical/interface documentation, protocol and authenticated command acknowledgements, bench tests, fault handling, and a qualified hardware review.
6. Production smart-bank design with local cutoff enforcement, trusted time, authenticated bank identity, and battery/electrical safety validation. The current TP6000 label does not establish remote cutoff capability.
7. Deployment pipeline, staging environment, monitoring/alerting, restore drills, load/security testing, and a controlled pilot at one location.

## Hardware interlock
`HARDWARE_ENABLED` remains false. Do not change it until all controller evidence and tests above exist. Never send guessed serial, USB, GPIO, Bluetooth, or network commands to a cabinet.

## Local-only development webhook
`POST /api/v1/payments/webhooks/dev` is a test simulator. It is not Stripe and must be disabled or blocked at the edge in any deployed environment.
