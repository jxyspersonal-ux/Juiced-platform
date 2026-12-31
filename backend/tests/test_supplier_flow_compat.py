"""Supplier-parity flow test.

The supplier's ChargerPos app drives each rental through a fixed sequence of
backend calls (act=charging_rules, act=connection_token, act=create_paymentIntent,
act=order_information). In the owner's field video that backend returned failures,
so the kiosk showed "charging_rules:Failed", "create_paymentIntent:Failed" and
"There are no Rentable Power Banks".

These tests use the supplier flow as the behavioral spec and assert that JUICED's
own backend answers each step with real data instead of a failure. Stripe is
mocked; no live charge, no reader and no hardware release are involved.
"""
from types import SimpleNamespace

import pytest

import app.main as main_module
from app.models import Rental
from test_api import client, station_device_headers  # noqa: F401  (shared fixtures)

ADMIN = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}

# What the kiosk advertises on screen ("$6 FOR 30 MINUTES") and the approved catalog.
APPROVED_PLANS = {
    "30_minutes": (600, 30),
    "1_hour": (900, 60),
    "2_hours": (1500, 120),
}


def _register_station(c, machine_id, station_did):
    created = c.post("/api/v1/admin/machines", headers=ADMIN,
                     json={"id": machine_id, "name": machine_id, "station_did": station_did})
    assert created.status_code == 200, created.text
    return station_device_headers(c, ADMIN, machine_id)


def test_pricing_catalog_answers_where_supplier_charging_rules_failed(client):
    # Supplier step: act=charging_rules. Video showed "charging_rules:Failed".
    c, _ = client
    response = c.get("/api/v1/rental-plans")
    assert response.status_code == 200, response.text
    body = response.json()
    plans = {p["plan_id"]: p for p in body["plans"]}

    # A non-empty, correctly priced catalog is exactly what the failing screen lacked.
    assert plans, "catalog must never be empty, or the kiosk cannot offer a rental"
    assert set(plans) == set(APPROVED_PLANS)
    for plan_id, (amount_minor, minutes) in APPROVED_PLANS.items():
        assert plans[plan_id]["amount_minor"] == amount_minor
        assert plans[plan_id]["duration_minutes"] == minutes
        assert plans[plan_id]["currency"] == "usd"

    # The price the kiosk advertises in the video must be the one the server serves.
    assert plans["30_minutes"]["amount_minor"] == 600


def test_connection_token_answers_where_supplier_connection_token_failed(client, monkeypatch):
    # Supplier step: act=connection_token (Stripe Terminal reader handshake).
    c, _ = client
    station = _register_station(c, "machine-compat-token", "DID-COMPAT-TOKEN")

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setenv("STRIPE_TERMINAL_LOCATION_ID", "tml_test_juiced")
    monkeypatch.setattr(main_module.stripe.terminal.ConnectionToken, "create",
                        lambda **kwargs: SimpleNamespace(secret="ct_compat_secret"))

    response = c.post("/api/v1/terminal/connection-token", headers=station)
    assert response.status_code == 200, response.text
    assert response.json()["secret"] == "ct_compat_secret"


def test_full_rental_payment_flow_answers_where_create_paymentintent_failed(client, monkeypatch):
    # Supplier steps: create the rental, then act=create_paymentIntent.
    # Video showed "create_paymentIntent:Failed".
    c, sessions = client
    station = _register_station(c, "machine-compat-pay", "DID-COMPAT-PAY")

    # 1. Create the rental with the advertised 30-minute plan (server sets the price).
    created = c.post("/api/v1/device/rentals",
                     headers={**station, "Idempotency-Key": "compat-flow-key-0001"},
                     json={"id": "rental-compat-0001", "plan_id": "30_minutes"})
    assert created.status_code == 200, created.text
    rental = created.json()
    assert rental["amount_minor"] == 600
    assert rental["currency"] == "usd"
    assert rental["status"] == "awaiting_payment"

    # 2. Create the PaymentIntent for it. This is the call that failed in the field.
    captured = {}
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent, "create",
        lambda **kwargs: captured.update(kwargs) or SimpleNamespace(
            id="pi_compat_0001", client_secret="pi_compat_0001_secret"),
    )
    paid = c.post("/api/v1/rentals/rental-compat-0001/payment-intent", headers=station)
    assert paid.status_code == 200, paid.text
    body = paid.json()

    # A usable client secret is what lets the reader collect payment; this is the
    # concrete success the supplier backend failed to produce.
    assert body["client_secret"] == "pi_compat_0001_secret"
    assert body["amount_minor"] == 600
    assert body["currency"] == "usd"

    # The server priced the intent itself; the kiosk never chooses the amount.
    assert captured["amount"] == 600
    assert captured["currency"] == "usd"
    assert captured["metadata"]["station_did"] == "DID-COMPAT-PAY"

    # 3. Order status (supplier act=order_information) reflects the same rental.
    status = c.get("/api/v1/rentals/rental-compat-0001", headers=station)
    assert status.status_code == 200, status.text
    assert status.json()["payment_intent_id"] == "pi_compat_0001"

    db = sessions()
    assert db.get(Rental, "rental-compat-0001").payment_intent_id == "pi_compat_0001"
    db.close()


def test_live_stripe_key_is_refused_in_the_payment_flow(client, monkeypatch):
    # Parity with the supplier flow must not weaken the sandbox guard: a live key
    # is rejected before any PaymentIntent is created.
    c, _ = client
    station = _register_station(c, "machine-compat-live", "DID-COMPAT-LIVE")
    c.post("/api/v1/device/rentals",
           headers={**station, "Idempotency-Key": "compat-live-key-0001"},
           json={"id": "rental-compat-live", "plan_id": "30_minutes"})

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_live_not_allowed")
    created = []
    monkeypatch.setattr(main_module.stripe.PaymentIntent, "create",
                        lambda **kwargs: created.append(kwargs))
    blocked = c.post("/api/v1/rentals/rental-compat-live/payment-intent", headers=station)
    assert blocked.status_code == 503
    assert created == []
