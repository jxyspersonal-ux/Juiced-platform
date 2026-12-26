"""JUICED configurable extension and overdue policy calculations.

Pure policy functions: they calculate quotes only and never charge cards or
control hardware. Amounts are integer minor currency units (USD cents).
"""
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class OverduePolicy:
    grace_minutes: int = 5
    late_fee_minor: int = 300
    late_fee_interval_minutes: int = 60
    max_late_fee_minor: int = 1500

    def validate(self):
        if self.grace_minutes < 0 or self.late_fee_minor < 0:
            raise ValueError("Grace and fee values cannot be negative")
        if self.late_fee_interval_minutes <= 0 or self.max_late_fee_minor < 0:
            raise ValueError("Fee interval must be positive and cap nonnegative")


def _parse(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return dt.astimezone(timezone.utc)


def extension_quote(amount_minor: int, duration_minutes: int, extension_minutes: int):
    """Quote an extension at the original rental's effective per-minute rate."""
    if amount_minor < 0 or duration_minutes <= 0 or extension_minutes <= 0:
        raise ValueError("Amounts and durations must be positive (amount may be zero)")
    # Round up to the next cent so partial cents are never undercharged.
    cents = (amount_minor * extension_minutes + duration_minutes - 1) // duration_minutes
    return {"amount_minor": cents, "currency": "USD", "extension_minutes": extension_minutes}


def overdue_quote(expires_at: str, as_of: str, policy: OverduePolicy):
    """Return a capped fee quote; no fee during the grace period."""
    policy.validate()
    overdue_seconds = (_parse(as_of) - _parse(expires_at)).total_seconds()
    grace_seconds = policy.grace_minutes * 60
    if overdue_seconds <= grace_seconds:
        return {"overdue": False, "billable_minutes": 0, "fee_minor": 0}
    billable_seconds = overdue_seconds - grace_seconds
    intervals = int((billable_seconds + policy.late_fee_interval_minutes * 60 - 1)
                    // (policy.late_fee_interval_minutes * 60))
    fee = min(intervals * policy.late_fee_minor, policy.max_late_fee_minor)
    return {"overdue": True, "billable_minutes": int((billable_seconds + 59)//60),
            "fee_minor": fee}
