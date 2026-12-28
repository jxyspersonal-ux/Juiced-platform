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

## Runtime health checks

- `GET /health` is the liveness probe. It reports whether the API process is responding and intentionally does not depend on database availability.
- `GET /ready` is the readiness probe. It performs a bounded, read-only SQLite query and returns HTTP 503 when the configured database cannot be opened or queried. It never creates, initializes, seeds, or migrates the database, and its response does not expose connection details.
- Configure the hosting platform's process/liveness check to use `/health` and its traffic/readiness check to use `/ready`. Do not use readiness as liveness: a database outage should remove the instance from service without causing an unnecessary process restart loop.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.
