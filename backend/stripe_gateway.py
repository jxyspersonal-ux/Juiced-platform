"""Server-side Stripe Terminal gateway. Test-mode only; never handles card data."""
import os


class StripeConfigurationError(RuntimeError):
    pass


def configuration():
    secret = os.getenv("JUICED_STRIPE_SECRET_KEY", "").strip()
    webhook_secret = os.getenv("JUICED_STRIPE_WEBHOOK_SECRET", "").strip()
    location_id = os.getenv("JUICED_STRIPE_TERMINAL_LOCATION_ID", "").strip()
    if not secret.startswith("sk_test_"):
        raise StripeConfigurationError("A Stripe test-mode secret key (sk_test_) is required")
    if not webhook_secret.startswith("whsec_"):
        raise StripeConfigurationError("A Stripe webhook signing secret (whsec_) is required")
    if not location_id.startswith("tml_"):
        raise StripeConfigurationError("A Stripe Terminal test Location ID (tml_) is required")
    return secret, webhook_secret, location_id


def _sdk():
    try:
        import stripe
    except ImportError as exc:
        raise StripeConfigurationError("Stripe SDK is not installed; install backend requirements") from exc
    secret, webhook_secret, location_id = configuration()
    stripe.api_key = secret
    return stripe, webhook_secret, location_id


def create_connection_token():
    stripe, _, location_id = _sdk()
    token = stripe.terminal.ConnectionToken.create(location=location_id)
    return {"secret": token.secret, "location_id": location_id}


def create_payment_intent(rental_id, amount_minor, currency):
    stripe, _, _ = _sdk()
    intent = stripe.PaymentIntent.create(
        amount=int(amount_minor),
        currency=str(currency).lower(),
        payment_method_types=["card_present"],
        capture_method="automatic",
        description="JUICED power-bank rental",
        metadata={"juiced_rental_id": rental_id},
        idempotency_key="juiced-rental-" + rental_id,
    )
    return {
        "id": intent.id,
        "client_secret": intent.client_secret,
        "amount": int(intent.amount),
        "currency": str(intent.currency).lower(),
        "status": str(intent.status),
    }


def verify_webhook(raw_body, signature):
    stripe, webhook_secret, _ = _sdk()
    if not signature:
        raise ValueError("Missing Stripe-Signature header")
    return stripe.Webhook.construct_event(raw_body, signature, webhook_secret)
