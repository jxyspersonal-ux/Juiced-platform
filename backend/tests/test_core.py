from datetime import datetime, timezone

import pytest

from hardware_adapter import DisabledHardwareAdapter
from rental_lifecycle import (
    RentalClock,
    activate_after_dispense,
    confirm_output_disabled,
    confirm_return,
    evaluate_expiry,
)
from rental_policy import OverduePolicy, extension_quote, overdue_quote
from smart_bank import decide_output, issue_grant


def test_extension_quote_rounds_up_to_next_cent():
    assert extension_quote(100, 3, 1) == {
        "amount_minor": 34,
        "currency": "USD",
        "extension_minutes": 1,
    }


@pytest.mark.parametrize(
    "amount,duration,extension",
    [(-1, 30, 10), (100, 0, 10), (100, 30, 0)],
)
def test_extension_quote_rejects_invalid_inputs(amount, duration, extension):
    with pytest.raises(ValueError):
        extension_quote(amount, duration, extension)


def test_overdue_quote_respects_grace_period():
    policy = OverduePolicy(grace_minutes=5, late_fee_minor=300)
    quote = overdue_quote("2026-12-26T10:00:00Z", "2026-12-26T10:05:00Z", policy)
    assert quote == {"overdue": False, "billable_minutes": 0, "fee_minor": 0}


def test_overdue_quote_rounds_partial_interval_up_and_caps_fee():
    policy = OverduePolicy(grace_minutes=0, late_fee_minor=300,
                           late_fee_interval_minutes=60, max_late_fee_minor=500)
    quote = overdue_quote("2026-12-26T10:00:00Z", "2026-12-26T11:00:01Z", policy)
    assert quote["fee_minor"] == 500
    assert quote["overdue"] is True


def test_overdue_quote_rejects_timezone_naive_timestamp():
    with pytest.raises(ValueError):
        overdue_quote("2026-12-26T10:00:00", "2026-12-26T11:00:00Z", OverduePolicy())


def test_rental_clock_starts_only_after_matching_confirmed_dispense():
    rental = RentalClock("rental-123", "bank-1")
    active = activate_after_dispense(
        rental, "bank-1", True, "2026-12-26T10:00:00Z", 30
    )
    assert active.status == "active"
    assert active.expires_at == "2026-12-26T10:30:00+00:00"


def test_rental_clock_rejects_unconfirmed_or_wrong_bank_dispense():
    rental = RentalClock("rental-123", "bank-1")
    with pytest.raises(ValueError):
        activate_after_dispense(rental, "bank-1", False, "2026-12-26T10:00:00Z", 30)
    with pytest.raises(ValueError):
        activate_after_dispense(rental, "bank-2", True, "2026-12-26T10:00:00Z", 30)


def test_expiry_requires_separate_output_disabled_acknowledgement():
    rental = RentalClock(
        "rental-123", "bank-1", status="active",
        activated_at="2026-12-26T10:00:00+00:00",
        expires_at="2026-12-26T10:30:00+00:00",
    )
    pending = evaluate_expiry(rental, "2026-12-26T10:30:00Z")
    assert pending.status == "expired_pending_cutoff"
    with pytest.raises(ValueError):
        confirm_output_disabled(pending, "bank-1", "rental-123", False, "2026-12-26T10:31:00Z")
    expired = confirm_output_disabled(
        pending, "bank-1", "rental-123", True, "2026-12-26T10:31:00Z"
    )
    assert expired.status == "expired"


def test_return_requires_matching_bank_and_rental_confirmation():
    rental = RentalClock("rental-123", "bank-1", status="active")
    with pytest.raises(ValueError):
        confirm_return(rental, "bank-2", "rental-123", True, "2026-12-26T10:20:00Z")
    returned = confirm_return(
        rental, "bank-1", "rental-123", True, "2026-12-26T10:20:00Z"
    )
    assert returned.status == "returned"


def test_smart_bank_grant_is_bound_to_bank_and_expiry():
    key = b"k" * 32
    grant = issue_grant(key, "bank-1", "rental-123", "2026-12-26T11:00:00Z")
    decision = decide_output(
        grant, key, "bank-1",
        now=datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc),
    )
    assert decision.enabled is True


def test_smart_bank_fails_closed_for_wrong_bank_tampering_and_expiry():
    key = b"k" * 32
    grant = issue_grant(key, "bank-1", "rental-123", "2026-12-26T11:00:00Z")
    now = datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)
    assert not decide_output(grant, key, "bank-2", now=now).enabled

    tampered = {"payload": dict(grant["payload"]), "signature": grant["signature"]}
    tampered["payload"]["rental_id"] = "rental-other"
    assert not decide_output(tampered, key, "bank-1", now=now).enabled

    expired_now = datetime(2026, 12, 26, 11, 0, tzinfo=timezone.utc)
    assert not decide_output(grant, key, "bank-1", now=expired_now).enabled


def test_smart_bank_fails_closed_when_clock_is_untrusted():
    key = b"k" * 32
    grant = issue_grant(key, "bank-1", "rental-123", "2026-12-26T11:00:00Z")
    decision = decide_output(grant, key, "bank-1", clock_trusted=False)
    assert decision.enabled is False
    assert decision.reason == "untrusted_clock"


def test_disabled_hardware_adapter_never_sends_release_or_return_commands():
    adapter = DisabledHardwareAdapter()
    assert adapter.health("machine-1").accepted is False
    assert adapter.release_slot("machine-1", 1, "rental-123").completed is False
    assert adapter.confirm_return("machine-1", 1, "rental-123").accepted is False
