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

## HTTP request framing and read limits

The legacy HTTP handler rejects ambiguous body framing before route authorization or side effects:

- Every POST request must contain exactly one decimal `Content-Length`. Missing, duplicate, signed, comma-combined, or malformed values are rejected.
- Any `Transfer-Encoding` is rejected; chunked request parsing is deliberately not implemented. A request containing both transfer encoding and content length is rejected as conflicting framing.
- JSON request bodies are limited to 64,000 bytes. The explicit ad-media upload route retains its separate 50 MiB limit and requires a non-empty body.
- Incomplete bodies receive a deterministic client error. Header/body socket inactivity is bounded, and body delivery has an absolute deadline so periodic byte drips cannot keep a worker occupied indefinitely.
- Rejected or incomplete framing closes the connection so unread request bytes cannot be interpreted as a subsequent request.
- The server does not perform request-body parsing for unsupported transfer encodings and does not attempt to drain ambiguous bodies.

No custom chunked-transfer parser is enabled. Keep the framing limits and timeout tests aligned with any future Android or upload-client changes.
