# JUICED API service (MVP)

## Run locally

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export JUICED_ADMIN_TOKEN='replace-with-a-long-random-admin-token'
export JUICED_DEVICE_TOKEN='replace-with-a-different-long-random-device-token'
export STRIPE_SECRET_KEY='sk_test_...'
export STRIPE_WEBHOOK_SECRET='whsec_...'
export STRIPE_TERMINAL_LOCATION_ID='tml_...'
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

SQLite persists to `juiced.db` by default. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL for hosted deployment. Put the service behind HTTPS.

## Flow

1. Admin registers a machine and creates a rental.
2. Kiosk uses its device token to request a Stripe Terminal connection token.
3. Kiosk requests a server-created card-present PaymentIntent for the rental.
4. Stripe webhook signature is verified and the event ID is persisted for replay protection.
5. Vendor callback is authenticated and correlated by station DID plus vendor order ID.
6. Rental becomes active only after both Stripe success and vendor dispense STATUS=1.

## Vendor integration safety

The supplied vendor document does not fully define account-specific request serialization or callback authentication. The adapter therefore fails closed and sends no live command until the supplier confirms the HTTPS base URL, exact request encoding, callback authentication/retry scheme, account credentials and TS58 firmware behavior. This is an integration boundary, not a verified live station connection.

## Dashboard

Open `/admin/dashboard` and enter the admin bearer token. It displays persisted machines, rentals, payment states, revenue and vendor readiness. This is an MVP single-admin dashboard, not a hardened multi-user console.

## Release gates

Use PostgreSQL, managed secrets, HTTPS, restricted network access, backup/restore drills, durable webhook replay protection and audited admin identity before public launch. Verify sandbox end-to-end before enabling live mode. Never expose Stripe secret keys or vendor SecretKey to Android or browser code.
