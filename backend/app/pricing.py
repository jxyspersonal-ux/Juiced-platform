"""JUICED rental price catalog and post-processing commission calculations.

Stripe fees are supplied from the actual Stripe balance transaction; this module
never guesses or hardcodes a processor fee rate.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class RentalPlan:
    plan_id: str
    label: str
    amount_minor: int
    duration_minutes: int | None


RENTAL_PLANS = (
    RentalPlan("30_minutes", "30 minutes", 600, 30),
    RentalPlan("1_hour", "1 hour", 900, 60),
    RentalPlan("2_hours", "2 hours", 1500, 120),
    # The customer-facing price is established; the exact all-day duration
    # remains intentionally unset until the business defines its policy.
    RentalPlan("all_day", "All day", 3000, None),
)

LOCATION_COMMISSION_RATE = Decimal("0.15")


def list_rental_plans() -> list[dict[str, int | str | None]]:
    """Return a JSON-friendly immutable snapshot of the configured plans."""
    return [
        {
            "plan_id": plan.plan_id,
            "label": plan.label,
            "amount_minor": plan.amount_minor,
            "currency": "usd",
            "duration_minutes": plan.duration_minutes,
        }
        for plan in RENTAL_PLANS
    ]


def calculate_net_distribution(gross_minor: int, stripe_fee_minor: int) -> dict[str, int]:
    """Split actual post-Stripe-fee proceeds using integer cents.

    The location receives 15% of net proceeds, rounded to the nearest cent
    using conventional half-up rounding. JUICED receives the remainder.
    """
    if isinstance(gross_minor, bool) or not isinstance(gross_minor, int) or gross_minor <= 0:
        raise ValueError("gross_minor must be a positive integer number of cents")
    if isinstance(stripe_fee_minor, bool) or not isinstance(stripe_fee_minor, int) or stripe_fee_minor < 0:
        raise ValueError("stripe_fee_minor must be a non-negative integer number of cents")
    if stripe_fee_minor > gross_minor:
        raise ValueError("stripe_fee_minor cannot exceed gross_minor")

    net_minor = gross_minor - stripe_fee_minor
    location_minor = int(
        (Decimal(net_minor) * LOCATION_COMMISSION_RATE).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    return {
        "gross_minor": gross_minor,
        "stripe_fee_minor": stripe_fee_minor,
        "net_after_stripe_minor": net_minor,
        "location_commission_minor": location_minor,
        "juiced_net_minor": net_minor - location_minor,
    }
