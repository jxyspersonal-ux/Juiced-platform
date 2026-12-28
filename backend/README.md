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

## Currency contract (first release)

The first-location release is USD-only. Pricing creation accepts exactly the literal currency code `USD`; other currencies and lowercase variants are rejected. Quote selection explicitly selects USD and returns a conflict if legacy data contains multiple active USD rules for the same machine/duration. Existing non-USD pricing rules are not silently converted or deleted; they must be reviewed by an operator before the corresponding duration is configured in USD.

Owner financial totals (`gross_minor`, `spend_minor`, and location totals) are explicitly USD-only. Overview and reports also expose `gross_by_currency` so historical non-USD activity remains visible as separate currency buckets rather than being added to USD minor units. The response field `non_usd_paid_rentals` indicates records excluded from the USD total. Do not interpret a mixed-currency sum as a valid financial total.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.
