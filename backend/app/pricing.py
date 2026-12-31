"""JUICED rental price catalog and post-processing commission calculations.

Only fixed rental terms are exposed until the business defines the all-day cutoff.
Stripe fees are passed in from actual balance transactions; no processor rate is guessed.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class RentalPlan:
    plan_id: str
    label: str
    amount_minor: int
    duration_minutes: int


RENTAL_PLANS = (
    RentalPlan("30_minutes", "30 minutes", 600, 30),
    RentalPlan("1_hour", "1 hour", 900, 60),
    RentalPlan("2_hours", "2 hours", 1500, 120),
)

LOCATION_COMMISSION_RATE = Decimal("0.15")


def list_rental_plans() -> list[dict[str, int | str]]:
    return [
        {"plan_id": p.plan_id, "label": p.label, "amount_minor": p.amount_minor,
         "currency": "usd", "duration_minutes": p.duration_minutes}
        for p in RENTAL_PLANS
    ]


def calculate_net_distribution(gross_minor: int, stripe_fee_minor: int) -> dict[str, int]:
    if isinstance(gross_minor, bool) or not isinstance(gross_minor, int) or gross_minor <= 0:
        raise ValueError("gross_minor must be a positive integer number of cents")
    if isinstance(stripe_fee_minor, bool) or not isinstance(stripe_fee_minor, int) or stripe_fee_minor < 0:
        raise ValueError("stripe_fee_minor must be a non-negative integer number of cents")
    if stripe_fee_minor > gross_minor:
        raise ValueError("stripe_fee_minor cannot exceed gross_minor")
    net = gross_minor - stripe_fee_minor
    location = int((Decimal(net) * LOCATION_COMMISSION_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {"gross_minor": gross_minor, "stripe_fee_minor": stripe_fee_minor,
            "net_after_stripe_minor": net, "location_commission_minor": location,
            "juiced_net_minor": net - location}
