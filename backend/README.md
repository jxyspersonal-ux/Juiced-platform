# JUICED Backend

## Current components

- `app/main.py` — FastAPI service, authenticated admin and kiosk routes, Stripe Terminal connection tokens, card-present PaymentIntents, webhook reconciliation, vendor callbacks, dashboard serving.
- `app/database.py` / `app/models.py` — SQLAlchemy persistence for machines, rentals, Stripe events and device events.
- `app/vendor_terms.py` — HTTPS POST client for documented TERMS API operations; live dispatch is gated by explicit configuration.
- `app/vendor_callbacks.py` — parses vendor JSON, form-encoded and device key:value callback formats.
- `dashboard/index.html` — owner MVP for registering machines, creating rentals, viewing revenue/activity, querying stations and requesting paid rental dispense.
- Existing policy/lifecycle modules remain reference logic; hardware output remains disabled unless a verified vendor command path is configured.

## Local development

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export JUICED_ADMIN_TOKEN='long-random-admin-token'
export JUICED_DEVICE_TOKEN='different-long-random-device-token'
export STRIPE_SECRET_KEY='sk_test_...'
export STRIPE_WEBHOOK_SECRET='whsec_...'
export STRIPE_TERMINAL_LOCATION_ID='tml_...'
uvicorn app.main:app --reload
```

SQLite is the default local database. For PostgreSQL, use the root Docker Compose configuration and copy `.env.example` to `.env`. Never commit `.env`.

## API flow

1. Admin registers machine and rental; each rental gets a unique numeric vendor order ID.
2. Kiosk obtains a Stripe Terminal connection token and a server-created card-present PaymentIntent.
3. Stripe webhook signature is verified; Stripe event IDs are persisted to reject duplicates.
4. After payment success, an authenticated admin can request station dispense. TERMS request acceptance is not physical dispense confirmation.
5. TERMS callback is correlated by stable DIDINFO and ORDERID. Only rent_confirm STATUS=1 confirms dispense.
6. Rental clock starts only after both Stripe success and correlated dispense confirmation.
7. return_back is correlated by DIDINFO and battery ID and closes the rental; return_key is recorded as a failed return event.

## Vendor API safety gate

The API uses the documented POST URL pattern `/index.php?mod=controllers&act=mini_api_v2&opt=...` and common fields AppID, SecretKey and did. Cable rental uses `popup_confirm_with_cable` with cable and numeric orderid. The default request body is form-encoded, but the supplier must confirm this for the account before setting `JUICED_VENDOR_REQUEST_FORMAT_VERIFIED=true`. The callback token must also be agreed with the supplier; the supplied document does not specify callback authentication. Live commands remain disabled by default.

## Tests and deployment

```bash
python -m pytest -q
```

Run with Docker Compose from the repository root for PostgreSQL persistence. For existing pre-integration databases, apply `migrations/0002_vendor_dispense_fields.sql` once before deploying this version. Production still requires TLS termination, managed secrets, admin identity/MFA, backup and restore drills, monitoring, and end-to-end sandbox validation.
