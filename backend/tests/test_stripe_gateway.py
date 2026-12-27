import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
import stripe_gateway


class StripeGatewayTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "JUICED_STRIPE_SECRET_KEY": "sk_test_example",
            "JUICED_STRIPE_WEBHOOK_SECRET": "whsec_example",
            "JUICED_STRIPE_TERMINAL_LOCATION_ID": "tml_test_location",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_live_secret_key_is_rejected(self):
        os.environ["JUICED_STRIPE_SECRET_KEY"] = "sk_live_not_allowed"
        with self.assertRaises(stripe_gateway.StripeConfigurationError):
            stripe_gateway.configuration()

    def test_missing_terminal_location_is_rejected(self):
        os.environ.pop("JUICED_STRIPE_TERMINAL_LOCATION_ID")
        with self.assertRaises(stripe_gateway.StripeConfigurationError):
            stripe_gateway.configuration()

    def test_payment_intent_is_card_present_and_rental_idempotent(self):
        calls = {}
        class FakePaymentIntent:
            @staticmethod
            def create(**kwargs):
                calls.update(kwargs)
                return types.SimpleNamespace(id="pi_test", client_secret="pi_test_secret", amount=600, currency="usd", status="requires_payment_method")
        fake = types.SimpleNamespace(PaymentIntent=FakePaymentIntent)
        with patch.dict(sys.modules, {"stripe": fake}):
            result = stripe_gateway.create_payment_intent("rental-12345678", 600, "USD")
        self.assertEqual(result["id"], "pi_test")
        self.assertEqual(calls["payment_method_types"], ["card_present"])
        self.assertEqual(calls["capture_method"], "automatic")
        self.assertEqual(calls["metadata"]["juiced_rental_id"], "rental-12345678")
        self.assertEqual(calls["idempotency_key"], "juiced-rental-rental-12345678")

    def test_connection_token_is_scoped_to_configured_location(self):
        calls = {}
        class FakeConnectionToken:
            @staticmethod
            def create(**kwargs):
                calls.update(kwargs)
                return types.SimpleNamespace(secret="pst_test_secret")
        fake = types.SimpleNamespace(terminal=types.SimpleNamespace(ConnectionToken=FakeConnectionToken))
        with patch.dict(sys.modules, {"stripe": fake}):
            result = stripe_gateway.create_connection_token()
        self.assertEqual(calls, {"location": "tml_test_location"})
        self.assertEqual(result["secret"], "pst_test_secret")

    def test_webhook_verification_uses_raw_bytes_and_configured_secret(self):
        calls = {}
        class FakeWebhook:
            @staticmethod
            def construct_event(payload, sig_header, secret):
                calls.update(payload=payload, signature=sig_header, secret=secret)
                return {"id": "evt_test"}
        fake = types.SimpleNamespace(Webhook=FakeWebhook)
        raw = b'{ "type" : "payment_intent.succeeded" }'
        with patch.dict(sys.modules, {"stripe": fake}):
            event = stripe_gateway.verify_webhook(raw, "t=1,v1=signature")
        self.assertEqual(event["id"], "evt_test")
        self.assertEqual(calls, {"payload": raw, "signature": "t=1,v1=signature", "secret": "whsec_example"})


if __name__ == "__main__":
    unittest.main()
