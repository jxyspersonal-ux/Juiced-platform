"""Read actual Stripe BalanceTransaction fees with verifiable gross-amount provenance."""
import stripe


def _minor(value, label: str, *, positive: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or (value <= 0 if positive else value < 0):
        qualifier = "positive" if positive else "non-negative"
        raise ValueError(f"Stripe {label} must be a {qualifier} integer in minor units")
    return value


def _currency(value, label: str) -> str:
    currency = str(value or "").lower()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError(f"Stripe {label} must be a three-letter currency")
    return currency


def retrieve_stripe_fee_details(payment_intent_id: str) -> dict | None:
    """Return verified gross/fee details, or None until a settled balance transaction exists.

    A fee is not attributable to a JUICED rental unless the PaymentIntent amount received,
    Charge gross, and BalanceTransaction gross all agree. Stripe's net must equal gross
    less fee. Refund/negative balance transactions are intentionally not reconciled here.
    """
    intent = stripe.PaymentIntent.retrieve(
        payment_intent_id,
        expand=["latest_charge.balance_transaction"],
    )
    if getattr(intent, "id", None) != payment_intent_id:
        raise ValueError("Stripe returned a different PaymentIntent")

    intent_currency = _currency(getattr(intent, "currency", None), "PaymentIntent currency")
    amount_received = _minor(getattr(intent, "amount_received", None), "PaymentIntent amount_received", positive=True)
    latest_charge = getattr(intent, "latest_charge", None)
    if not latest_charge:
        return None
    if isinstance(latest_charge, str):
        charge = stripe.Charge.retrieve(latest_charge, expand=["balance_transaction"])
    else:
        charge = latest_charge

    charge_id = getattr(charge, "id", None)
    charge_payment_intent = getattr(charge, "payment_intent", None)
    if hasattr(charge_payment_intent, "id"):
        charge_payment_intent = charge_payment_intent.id
    if not charge_id or charge_payment_intent != payment_intent_id:
        raise ValueError("Stripe Charge does not belong to the requested PaymentIntent")

    charge_currency = _currency(getattr(charge, "currency", None), "Charge currency")
    charge_amount = _minor(getattr(charge, "amount", None), "Charge amount", positive=True)
    if charge_currency != intent_currency or charge_amount != amount_received:
        raise ValueError("Stripe Charge gross amount or currency does not match its PaymentIntent")

    balance_transaction = getattr(charge, "balance_transaction", None)
    if not balance_transaction:
        return None
    if isinstance(balance_transaction, str):
        balance_transaction = stripe.BalanceTransaction.retrieve(balance_transaction)

    transaction_id = getattr(balance_transaction, "id", None)
    source_id = getattr(balance_transaction, "source", None)
    if hasattr(source_id, "id"):
        source_id = source_id.id
    if not transaction_id or source_id != charge_id:
        raise ValueError("Stripe BalanceTransaction does not match the Charge")

    transaction_currency = _currency(getattr(balance_transaction, "currency", None), "BalanceTransaction currency")
    transaction_amount = _minor(getattr(balance_transaction, "amount", None), "BalanceTransaction amount", positive=True)
    transaction_net = _minor(getattr(balance_transaction, "net", None), "BalanceTransaction net")
    fee_minor = _minor(getattr(balance_transaction, "fee", None), "BalanceTransaction fee")
    if transaction_currency != intent_currency:
        raise ValueError("Stripe BalanceTransaction currency does not match its PaymentIntent and Charge")
    if transaction_amount != charge_amount or transaction_amount != amount_received:
        raise ValueError("Stripe BalanceTransaction gross amount does not match its PaymentIntent and Charge")
    if transaction_net != transaction_amount - fee_minor:
        raise ValueError("Stripe BalanceTransaction net does not equal gross less fee")

    return {
        "charge_id": charge_id,
        "balance_transaction_id": transaction_id,
        "gross_minor": transaction_amount,
        "fee_minor": fee_minor,
        "currency": transaction_currency,
    }
