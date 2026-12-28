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

## Health checks

- `GET /health` is the **liveness** probe. It reports that the HTTP process is responding and intentionally does not depend on database availability.
- `GET /readyz` is the **readiness** probe. It opens the configured SQLite database and executes a read-only `SELECT 1`. It returns HTTP 200 when the database is usable and HTTP 503 with a generic `not_ready` status when it is unavailable.
- The readiness probe never initializes, seeds, migrates, or writes to the database. It does not expose database paths or SQLite error details.
- Configure the hosting platform's process/liveness check to use `/health` and its traffic-readiness check to use `/readyz`. If the hosting platform supports only one health path, select based on whether the check is intended to restart a dead process or keep an unready instance out of service; do not treat liveness as proof that rentals can be served.
