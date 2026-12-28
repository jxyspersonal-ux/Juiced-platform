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

## Owner report date-range semantics

For `GET /api/v1/admin/reports?start=...&end=...`, both bounds must be offset-aware ISO 8601 timestamps. The API normalizes them to UTC before comparing stored timestamps. The interval is start-inclusive and end-exclusive; a missing timezone, unpaired bound, or end not later than start returns HTTP 400:

- `totals`, `locations`, and `rental_status` describe rentals whose `created_at` falls in the requested interval. The location join keeps locations with zero matching rentals visible.
- `campaigns` counts impression/click events whose `ad_events.occurred_at` falls in the same interval. Campaigns with no matching events remain present with zero counts.
- `bank_status` is a current inventory snapshot, not a historical period total. The response labels it with `bank_status_scope: "current_snapshot"` and an `bank_status_as_of` timestamp.
- When no interval is supplied, rental and ad-event sections retain their all-time behavior; the bank inventory section remains a current snapshot.
