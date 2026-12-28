from types import SimpleNamespace

import pytest

from app import settlement


def test_retrieve_stripe_fee_reads_expanded_balance_transaction(monkeypatch):
    charge = SimpleNamespace(balance_transaction=SimpleNamespace(fee=73))
    intent = SimpleNamespace(latest_charge=charge)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    assert settlement.retrieve_stripe_fee_minor("pi_fee_test") == 73


def test_retrieve_stripe_fee_fetches_charge_and_balance_transaction(monkeypatch):
    intent = SimpleNamespace(latest_charge="ch_fee_test")
    charge = SimpleNamespace(balance_transaction="txn_fee_test")
    balance = SimpleNamespace(fee=81)
    calls = []
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    monkeypatch.setattr(settlement.stripe.Charge, "retrieve", lambda charge_id, expand: (calls.append(("charge", charge_id)) or charge))
    monkeypatch.setattr(settlement.stripe.BalanceTransaction, "retrieve", lambda transaction_id: (calls.append(("balance", transaction_id)) or balance))
    assert settlement.retrieve_stripe_fee_minor("pi_fee_test") == 81
    assert calls == [("charge", "ch_fee_test"), ("balance", "txn_fee_test")]


def test_retrieve_stripe_fee_returns_none_before_balance_transaction(monkeypatch):
    intent = SimpleNamespace(latest_charge=None)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    assert settlement.retrieve_stripe_fee_minor("pi_fee_pending") is None


@pytest.mark.parametrize("fee", [-1, True, "50", None])
def test_retrieve_stripe_fee_rejects_invalid_balance_transaction_fee(monkeypatch, fee):
    intent = SimpleNamespace(latest_charge=SimpleNamespace(balance_transaction=SimpleNamespace(fee=fee)))
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_minor("pi_fee_invalid")
