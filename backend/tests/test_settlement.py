from types import SimpleNamespace

import pytest

from app import settlement


def stripe_fixture(*, intent_amount=600, charge_amount=600, transaction_amount=600,
                   transaction_net=527, fee=73, intent_currency="usd",
                   charge_currency="usd", transaction_currency="usd",
                   payment_intent_id="pi_fee_73", charge_payment_intent="pi_fee_73",
                   source="ch_fee_73"):
    balance = SimpleNamespace(id="txn_fee_73", source=source, amount=transaction_amount,
                              net=transaction_net, fee=fee, currency=transaction_currency)
    charge = SimpleNamespace(id="ch_fee_73", payment_intent=charge_payment_intent,
                              amount=charge_amount, currency=charge_currency,
                              balance_transaction=balance)
    intent = SimpleNamespace(id=payment_intent_id, amount_received=intent_amount,
                             currency=intent_currency, latest_charge=charge)
    return intent, charge, balance


def install_intent(monkeypatch, intent):
    monkeypatch.setattr(settlement.stripe.PaymentIntent, "retrieve",
                        lambda payment_intent_id, expand: intent)


def test_retrieve_stripe_fee_details_reads_expanded_balance_transaction(monkeypatch):
    intent, _, _ = stripe_fixture()
    install_intent(monkeypatch, intent)
    assert settlement.retrieve_stripe_fee_details("pi_fee_73") == {
        "charge_id": "ch_fee_73", "balance_transaction_id": "txn_fee_73",
        "gross_minor": 600, "fee_minor": 73, "currency": "usd"
    }


def test_retrieve_stripe_fee_details_fetches_charge_and_balance_transaction(monkeypatch):
    balance = SimpleNamespace(id="txn_fee_81", source="ch_fee_81", amount=900,
                              net=819, fee=81, currency="usd")
    charge = SimpleNamespace(id="ch_fee_81", payment_intent="pi_fee_81",
                             amount=900, currency="usd", balance_transaction="txn_fee_81")
    intent = SimpleNamespace(id="pi_fee_81", amount_received=900, currency="usd",
                             latest_charge="ch_fee_81")
    calls = []
    install_intent(monkeypatch, intent)
    monkeypatch.setattr(settlement.stripe.Charge, "retrieve",
                        lambda charge_id, expand: (calls.append(("charge", charge_id)) or charge))
    monkeypatch.setattr(settlement.stripe.BalanceTransaction, "retrieve",
                        lambda transaction_id: (calls.append(("balance", transaction_id)) or balance))
    assert settlement.retrieve_stripe_fee_details("pi_fee_81")["fee_minor"] == 81
    assert calls == [("charge", "ch_fee_81"), ("balance", "txn_fee_81")]


def test_retrieve_stripe_fee_details_returns_none_before_charge_or_balance_transaction(monkeypatch):
    intent = SimpleNamespace(id="pi_fee_pending", amount_received=600, currency="usd", latest_charge=None)
    install_intent(monkeypatch, intent)
    assert settlement.retrieve_stripe_fee_details("pi_fee_pending") is None


@pytest.mark.parametrize("field,value", [
    ("fee", -1), ("fee", True), ("fee", "50"), ("fee", None),
    ("amount", 0), ("amount", True), ("net", "527"),
])
def test_retrieve_stripe_fee_details_rejects_invalid_balance_transaction_amounts(monkeypatch, field, value):
    intent, _, balance = stripe_fixture()
    setattr(balance, field, value)
    install_intent(monkeypatch, intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_fee_73")


@pytest.mark.parametrize("kwargs", [
    {"intent_amount": 601},
    {"charge_amount": 601},
    {"transaction_amount": 601, "transaction_net": 528},
    {"intent_currency": "eur"},
    {"charge_currency": "eur"},
    {"transaction_currency": "eur"},
    {"charge_payment_intent": "pi_another"},
    {"source": "ch_another"},
    {"transaction_net": 526},
])
def test_retrieve_stripe_fee_details_rejects_gross_currency_and_source_mismatches(monkeypatch, kwargs):
    intent, _, _ = stripe_fixture(**kwargs)
    install_intent(monkeypatch, intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_fee_73")


def test_retrieve_stripe_fee_details_rejects_payment_intent_id_mismatch(monkeypatch):
    intent, _, _ = stripe_fixture(payment_intent_id="pi_other")
    install_intent(monkeypatch, intent)
    with pytest.raises(ValueError):
        settlement.retrieve_stripe_fee_details("pi_fee_73")
