# JUICED Backend

Python 3.10+ reference backend for rental policy, device inventory, machine operations, operator workflows, and API integration.

## Source layout

- `app.py` — API application and operator endpoints.
- `rental_lifecycle.py` — evidence-based rental state transitions.
- `rental_policy.py` — extension and overdue fee calculations.
- `smart_bank.py` — signed authorization reference model for smart-bank firmware.
- `hardware_adapter.py` — fail-closed hardware abstraction boundary.
- `openapi.yaml` — API contract.
- `tests/` — automated backend tests.
- `dashboard.html` and `kiosk.html` — browser interfaces.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

The backend currently uses the Python standard library for its core runtime. The test suite requires pytest.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.


## Stripe Terminal sandbox integration (in progress)
The backend includes a test-mode-only Stripe Terminal adapter:
- `POST /api/v1/terminal/connection-token` returns a location-scoped Terminal connection token.
- `POST /api/v1/rentals/{rental_id}/payment-intent` creates or reuses a server-side `card_present` PaymentIntent using a rental-bound Stripe idempotency key.
- Both device endpoints require `Authorization: Bearer <JUICED_PAYMENT_DEVICE_TOKEN>`.
- `POST /api/v1/payments/webhooks/stripe` verifies the Stripe signature against the original request bytes, accepts test-mode events only, and reconciles only a registered PaymentIntent with matching rental metadata, amount, and currency.
- Successful webhooks are idempotent. Failed-payment events are recorded but never mark a rental paid.
- Stripe secret keys and webhook secrets stay on the server. Never put them in the Android app or repository.

Required server environment variables:
- `JUICED_STRIPE_SECRET_KEY`: Stripe test secret key beginning `sk_test_`.
- `JUICED_STRIPE_WEBHOOK_SECRET`: Stripe test webhook signing secret beginning `whsec_`.
- `JUICED_STRIPE_TERMINAL_LOCATION_ID`: Stripe test Terminal Location ID beginning `tml_`.
- `JUICED_PAYMENT_DEVICE_TOKEN`: random device bearer token of at least 32 characters.

The adapter deliberately rejects live-mode secret keys and live-mode webhook events. Configure Stripe test credentials only in a private local environment or secret manager. The API must be served over HTTPS for the Android device. CI uses mocked Stripe responses and does not contact Stripe. This is not production-ready: per-machine credential provisioning, deployment HTTPS, operational monitoring, refunds/reconciliation, and actual M2 device testing remain release gates. Hardware fulfillment remains disabled.
