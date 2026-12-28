from types import SimpleNamespace

import pytest

from app import settlement


def test_retrieve_stripe_fee_details_reads_expanded_balance_transaction(monkeypatch):
    balance = SimpleNamespace(id="txn_fee_73", source="ch_fee_73", fee=73, currency="usd")
    charge = SimpleNamespace(id="ch_fee_73", payment_intent="pi_fee_73", balance_transaction=balance)
    intent = SimpleNamespace(id="pi_fee_73", latest_charge=charge)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    assert settlement.retrieve_stripe_fee_details("pi_fee_73") == {
        "charge_id":"ch_fee_73","balance_transaction_id":"txn_fee_73","fee_minor":73,"currency":"usd"
    }


def test_retrieve_stripe_fee_details_fetches_charge_and_balance_transaction(monkeypatch):
    intent = SimpleNamespace(id="pi_fee_81", latest_charge="ch_fee_81")
    charge = SimpleNamespace(id="ch_fee_81", payment_intent="pi_fee_81", balance_transaction="txn_fee_81")
    balance = SimpleNamespace(id="txn_fee_81", source="ch_fee_81", fee=81, currency="usd")
    calls = []
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    monkeypatch.setattr(settlement.stripe.Charge, "retrieve", lambda charge_id, expand: (calls.append(("charge", charge_id)) or charge))
    monkeypatch.setattr(settlement.stripe.BalanceTransaction, "retrieve", lambda transaction_id: (calls.append(("balance", transaction_id)) or balance))
    assert settlement.retrieve_stripe_fee_details("pi_fee_81")["fee_minor"] == 81
    assert calls == [("charge", "ch_fee_81"), ("balance", "txn_fee_81")]


def test_retrieve_stripe_fee_details_returns_none_before_charge_settles(monkeypatch):
    intent = SimpleNamespace(id="pi_fee_pending", latest_charge=None)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    assert settlement.retrieve_stripe_fee_details("pi_fee_pending") is None


@pytest.mark.parametrize("fee", [-1, True, "50", None])
def test_retrieve_stripe_fee_details_rejects_invalid_fee(monkeypatch, fee):
    balance = SimpleNamespace(id="txn_invalid", source="ch_invalid", fee=fee, currency="usd")
    charge = SimpleNamespace(id="ch_invalid", payment_intent="pi_invalid", balance_transaction=balance)
    intent = SimpleNamespace(id="pi_invalid", latest_charge=charge)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_invalid")


def test_retrieve_stripe_fee_details_rejects_charge_or_transaction_mismatch(monkeypatch):
    balance = SimpleNamespace(id="txn_other", source="ch_other", fee=50, currency="usd")
    charge = SimpleNamespace(id="ch_other", payment_intent="pi_different", balance_transaction=balance)
    intent = SimpleNamespace(id="pi_requested", latest_charge=charge)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_requested")


def test_retrieve_stripe_fee_details_rejects_balance_transaction_from_other_charge(monkeypatch):
    balance = SimpleNamespace(id="txn_wrong_source", source="ch_other", fee=50, currency="usd")
    charge = SimpleNamespace(id="ch_expected", payment_intent="pi_expected", balance_transaction=balance)
    intent = SimpleNamespace(id="pi_expected", latest_charge=charge)
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve", lambda payment_intent_id, expand: intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_expected")
