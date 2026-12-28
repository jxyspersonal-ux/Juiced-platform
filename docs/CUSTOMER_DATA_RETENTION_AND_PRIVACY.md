# JUICED customer-data inventory and privacy workflow

## Current personal-data inventory

The backend currently stores the following customer-linked information:

| Record | Fields / linkage | Operational purpose |
|---|---|---|
| `customers` | `customer_ref`, display name, email, phone, status, creation time | Customer lookup and contact workflows |
| `rentals` | `customer_ref`, rental status, machine, duration, amount, currency, lifecycle timestamps | Rental fulfillment, customer history, accounting evidence |
| `payments` | Rental foreign key, provider and provider/event references, status, amount, currency, verification time | Payment reconciliation and dispute evidence |
| `support_cases` | Optional `contact_ref` and rental foreign key, category, description, status, timestamps | Customer support and issue resolution |
| `audit_logs` | Actor, action, entity reference, metadata, timestamp | Operational accountability and change traceability |

Support-case descriptions and audit metadata may contain personal information entered by operators. They must be treated as potentially sensitive even though they are not dedicated profile columns.

## Retention policy: approval required

This repository does not establish legally required retention periods. No numeric retention period is asserted here. Before production use, the business owner and qualified legal/privacy counsel must approve a documented schedule for each record category, including applicable jurisdiction, accounting obligations, payment disputes, support needs, and deletion exceptions.

Until that approval exists:
- Hard deletion remains disabled in the application workflow.
- No scheduled purge or bulk anonymization is enabled.
- Financial evidence, provider references, rental state history, and audit records are not removed by this preview feature.
- A preview marked eligible is not authorization to anonymize; it only reports the blockers currently modeled by the backend.

## Preview endpoint

Administrators can inspect the linked-record counts and modeled blockers with:

`GET /api/v1/admin/customers/{customer_ref}/privacy-preview`

The endpoint is admin-authenticated and does not return display name, email, phone, support descriptions, payment provider references, or audit metadata. It reports counts by status and blocks a future anonymization action when it finds:
- Any rental not in the confirmed `returned` state. This includes active rentals and rentals that are paid but still awaiting confirmed physical dispense; unknown future rental states fail closed as blockers.
- A payment in a modeled unresolved state (`pending`, `processing`, `requires_action`, `awaiting_payment`, or `requires_payment_method`).
- A support case in `open` or `in_progress`.

The response explicitly marks itself `preview_only`; it does not modify customer, rental, payment, support, or audit data. The blocker list is intentionally conservative and must be reviewed as the payment and support state machines evolve.

### Dispute-coverage limitation

The current backend schema has no dedicated dispute or chargeback record/state, and the privacy-preview query does not retrieve dispute status from Stripe. A payment's provider reference and ordinary payment status are not evidence that no dispute exists or that a dispute is resolved. Consequently, the preview currently cannot detect open or unresolved disputes. Until dispute state is persisted and reconciled into the backend, **a preview response with `eligible: true` is not a complete eligibility determination and must not authorize anonymization**. The future protected-record check must include open, under-review, and otherwise unresolved disputes, with tests for both blocking and resolved states. Do not make a live Stripe request during a privacy preview or infer dispute status from a missing local record.


## Next implementation gate

Before adding an apply-anonymization endpoint, define and approve:
1. The complete retention schedule and protected-record matrix.
2. The canonical customer reference strategy for replacing identifiers without breaking joins.
3. Treatment of free-text support descriptions and audit metadata that may contain PII.
4. A controlled, auditable recovery procedure and idempotency semantics.
5. Tests proving preserved accounting evidence and no PII in logs or new audit metadata.

No production migration, customer mutation, or hard deletion is performed by this feature.
