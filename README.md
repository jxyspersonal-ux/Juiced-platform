# JUICED Platform

JUICED is a power-bank rental platform for smart charging kiosks. It combines an Android payment companion, Stripe Terminal card-present payments, rental lifecycle management, vendor station control, persistent operations data and an owner dashboard.

## Current development scope

- Android kiosk app for TS58 / Android 10 / 32-bit ARM, with simulated-reader and physical Reader M2 Bluetooth discovery.
- FastAPI backend with SQLite local mode, PostgreSQL deployment and a separate durable station-command worker.
- Stripe Terminal connection tokens, server-created card-present PaymentIntents and signed webhook reconciliation.
- Vendor TERMS integration with guarded dispense, callback correlation and return handling.
- Owner dashboard for machines, rentals, payment states, revenue and station operations.

## Quick start

Copy `.env.example` to `.env`, replace all placeholder values, then run:

```bash
docker compose up --build
```

The API and background command worker run as separate services. The API is available on port 8000. Health: `/health`. Owner dashboard: `/admin/dashboard`.

For local Python development see [backend README](backend/README.md). Engineering status and external release gates are in [PROJECT_STATUS](docs/PROJECT_STATUS.md). Vendor request and callback details are in [DEVICE_API_INTEGRATION](docs/DEVICE_API_INTEGRATION.md).

## Safety

Stripe secret keys, vendor SecretKey and bearer tokens are server-only. The backend rejects live Stripe keys in sandbox endpoints. Vendor commands remain disabled until the account HTTPS URL, credentials, request encoding and callback authentication are verified. Rental time starts only after verified payment and correlated physical dispense confirmation.

This is an MVP under development, not yet production-ready. Physical TS58 and Reader M2 validation, production admin identity, hosting security, monitoring and recovery testing remain required.
