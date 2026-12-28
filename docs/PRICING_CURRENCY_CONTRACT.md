# First-release currency contract

JUICED's first-release pricing and owner financial summaries use **USD only**. Minor currency units are not interchangeable: summing cents, pence, or other currency minor units into one unlabeled total is invalid.

## API rules

- New pricing rules must specify exactly `USD`. Other values, including `EUR`, arbitrary three-letter strings, and lowercase `usd`, are rejected.
- A machine may have only one pricing rule for a given duration. Currency is not part of the uniqueness key.
- Quote creation requires exactly one active rule for the machine and duration and requires that rule to be USD.
- If an existing database contains an active non-USD rule or multiple active rules for the same machine and duration, quote creation fails closed with a conflict. An administrator must review and remove or correct the legacy configuration before customer checkout can proceed.
- A legacy non-USD rule cannot be edited through the standard pricing update endpoint; it must be removed through the existing controlled admin delete workflow.

## Financial aggregates

The overview and reports keep their existing USD `gross_minor` field, but calculate it from USD rentals only. They also return `gross_by_currency` and a count of paid/active/returned non-USD rentals so legacy records remain visible without being silently added to USD totals.

## Operational migration note

This change does not rewrite existing rental, quote, payment, or pricing records. Before launch, review any existing non-USD or duplicate active pricing rules. Resolve them deliberately; do not bulk-convert historical amounts or currency labels. No live payment or hardware behavior is changed.
