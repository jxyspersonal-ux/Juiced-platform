# JUICED Backend Core

Python 3.10+ reference modules for rental policy, rental lifecycle evidence,
smart-bank authorization, and the disabled-by-default hardware boundary.

## Current source layout

- `rental_lifecycle.py` — evidence-based rental state transitions.
- `rental_policy.py` — extension and overdue-fee quote calculations.
- `smart_bank.py` — signed authorization reference model for future smart-bank firmware.
- `hardware_adapter.py` — fail-closed hardware abstraction; no cabinet protocol is implemented.
- `tests/test_core.py` — automated regression tests for the modules above.

This repository does not yet contain a deployed API application, database,
OpenAPI contract, owner dashboard, or kiosk web page. Those are future
implementation milestones, not completed components.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

The runtime modules use the Python standard library. Pytest is the test
dependency. CI runs the same test suite on pushes and pull requests.

## Critical safety boundaries

- A successful payment must be confirmed by trusted backend/provider state; a client callback is not sufficient.
- Physical battery release is disabled by default. Do not enable it until the TS58 cabinet-controller protocol and acknowledgements are verified on the actual hardware.
- The smart-bank module is a policy reference, not a USB power-switch driver.
- Do not commit Stripe keys, webhook secrets, signing keys, customer records, or production credentials.
