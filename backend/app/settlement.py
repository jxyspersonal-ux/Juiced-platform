"""Read actual Stripe BalanceTransaction fees without estimating processor rates."""
import stripe


def retrieve_stripe_fee_minor(payment_intent_id: str) -> int | None:
    """Return the actual fee in cents, or None while Stripe has not exposed it."""
    intent = stripe.PaymentIntent.retrieve(
        payment_intent_id,
        expand=["latest_charge.balance_transaction"],
    )
    latest_charge = getattr(intent, "latest_charge", None)
    if not latest_charge:
        return None
    if isinstance(latest_charge, str):
        charge = stripe.Charge.retrieve(latest_charge, expand=["balance_transaction"])
    else:
        charge = latest_charge
    balance_transaction = getattr(charge, "balance_transaction", None)
    if not balance_transaction:
        return None
    if isinstance(balance_transaction, str):
        balance_transaction = stripe.BalanceTransaction.retrieve(balance_transaction)
    fee_minor = getattr(balance_transaction, "fee", None)
    if isinstance(fee_minor, bool) or not isinstance(fee_minor, int) or fee_minor < 0:
        raise ValueError("Stripe BalanceTransaction did not contain a valid fee in minor units")
    return fee_minor
