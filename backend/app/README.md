# JUICED API

The API, database models, Stripe integration, vendor TERMS integration, durable device-command worker and owner dashboard are maintained in the parent backend package.

See [backend README](../README.md) for the current run instructions, environment variables, API lifecycle, deployment and release gates.

Quick local run from the repository root:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The service requires configured admin/device bearer tokens. Stripe sandbox endpoints require a test secret key, Terminal Location and webhook signing secret. Vendor live commands remain disabled unless the account request format and callback authentication have been verified.
