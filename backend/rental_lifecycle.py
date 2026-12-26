"""JUICED rental timing state machine (software reference only).

This module never controls a charger. It defines the evidence required before
JUICED may claim that a rental started, expired, or was returned.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timezone


@dataclass(frozen=True)
class RentalClock:
    rental_id: str
    bank_id: str
    status: str = "paid"
    activated_at: str | None = None
    expires_at: str | None = None
    output_disabled_at: str | None = None
    returned_at: str | None = None


def _dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def activate_after_dispense(rental: RentalClock, bank_id: str,
                             dispense_confirmed: bool, activated_at: str,
                             duration_minutes: int) -> RentalClock:
    """Start the billable clock only after confirmed physical dispense."""
    if rental.status != "paid":
        raise ValueError("Only a paid rental can be activated")
    if not dispense_confirmed:
        raise ValueError("Physical dispense confirmation is required")
    if bank_id != rental.bank_id:
        raise ValueError("Dispensed bank does not match assigned bank")
    if not isinstance(duration_minutes, int) or duration_minutes <= 0:
        raise ValueError("duration_minutes must be a positive integer")
    start = _dt(activated_at)
    expiry = start.timestamp() + duration_minutes * 60
    end = datetime.fromtimestamp(expiry, timezone.utc).isoformat()
    return replace(rental, status="active", activated_at=start.isoformat(), expires_at=end)


def evaluate_expiry(rental: RentalClock, now: str) -> RentalClock:
    """Mark cutoff pending at deadline; never claim cutoff from time alone."""
    if rental.status != "active" or not rental.expires_at:
        return rental
    if _dt(now) >= _dt(rental.expires_at):
        return replace(rental, status="expired_pending_cutoff")
    return rental


def confirm_output_disabled(rental: RentalClock, bank_id: str,
                            rental_id: str, confirmed: bool,
                            confirmed_at: str) -> RentalClock:
    if rental.status != "expired_pending_cutoff":
        raise ValueError("Rental is not awaiting expiry cutoff confirmation")
    if not confirmed or bank_id != rental.bank_id or rental_id != rental.rental_id:
        raise ValueError("Verified output-disabled confirmation is required")
    return replace(rental, status="expired", output_disabled_at=_dt(confirmed_at).isoformat())


def confirm_return(rental: RentalClock, bank_id: str, rental_id: str,
                   dock_confirmed: bool, returned_at: str) -> RentalClock:
    if rental.status not in {"active", "expired_pending_cutoff", "expired"}:
        raise ValueError("Rental is not in a returnable state")
    if not dock_confirmed or bank_id != rental.bank_id or rental_id != rental.rental_id:
        raise ValueError("Verified matching-bank dock confirmation is required")
    # A physical return ends possession even if an expiry acknowledgement was lost.
    return replace(rental, status="returned", returned_at=_dt(returned_at).isoformat())
