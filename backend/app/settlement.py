"""Read actual Stripe BalanceTransaction fees with verifiable source provenance."""
import stripe


def retrieve_stripe_fee_details(payment_intent_id: str) -> dict | None:
    """Return actual fee and Stripe source IDs, or None until the balance transaction exists."""
    intent = stripe.PaymentIntent.retrieve(
        payment_intent_id,
        expand=["latest_charge.balance_transaction"],
    )
    if getattr(intent, "id", None) != payment_intent_id:
        raise ValueError("Stripe returned a different PaymentIntent")
    latest_charge = getattr(intent, "latest_charge", None)
    if not latest_charge:
        return None
    if isinstance(latest_charge, str):
        charge = stripe.Charge.retrieve(
            latest_charge,
            expand=["balance_transaction"],
        )
    else:
        charge = latest_charge

    charge_id = getattr(charge, "id", None)
    charge_payment_intent = getattr(charge, "payment_intent", None)
    if hasattr(charge_payment_intent, "id"):
        charge_payment_intent = charge_payment_intent.id
    if not charge_id or charge_payment_intent != payment_intent_id:
        raise ValueError("Stripe Charge does not belong to the requested PaymentIntent")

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

    fee_minor = getattr(balance_transaction, "fee", None)
    currency = str(getattr(balance_transaction, "currency", "")).lower()
    if isinstance(fee_minor, bool) or not isinstance(fee_minor, int) or fee_minor < 0:
        raise ValueError("Stripe BalanceTransaction did not contain a valid fee in minor units")
    if len(currency) != 3:
        raise ValueError("Stripe BalanceTransaction did not contain a valid currency")

    return {
        "charge_id": charge_id,
        "balance_transaction_id": transaction_id,
        "fee_minor": fee_minor,
        "currency": currency,
    }
