"""Refund, dispute and reversal recording into the immutable adjustment ledger (#95).

Stripe events are mocked; no live charge, refund or dispute is created. Fees are
left NULL (not zero) until authoritative settlement data is retrieved.
"""
from types import SimpleNamespace

import pytest

import app.main as main_module
from app.models import Rental, StripeFinancialAdjustment, StripeAdjustmentEvent
from test_api import client, station_device_headers  # noqa: F401

ADMIN = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}


def _paid_rental(c, sessions, rental_id="rental-adj-0001", machine_id="machine-adj",
                 did="DID-ADJ", pi="pi_adj_1"):
    assert c.post("/api/v1/admin/machines", headers=ADMIN,
                  json={"id": machine_id, "name": machine_id, "station_did": did}).status_code == 200
    assert c.post("/api/v1/admin/rentals", headers=ADMIN, json={
        "id": rental_id, "machine_id": machine_id, "station_did": did,
        "amount_minor": 600, "duration_minutes": 30}).status_code == 200
    db = sessions()
    rental = db.get(Rental, rental_id)
    rental.payment_intent_id = pi
    rental.payment_status = "succeeded"
    db.commit()
    db.close()
    return rental_id, pi


def _send(c, monkeypatch, event):
    monkeypatch.setattr(main_module.stripe.Webhook, "construct_event",
                        lambda payload, signature, secret: event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    return c.post("/api/v1/stripe/webhook", content=b"{}",
                  headers={"Stripe-Signature": "test-signature"})


def _refund_event(event_id, pi, charge="ch_adj_1", refunds=((("re_1", 600),))):
    data = [SimpleNamespace(id=rid, amount=amt, currency="usd", created=1700000000)
            for rid, amt in refunds]
    return SimpleNamespace(id=event_id, type="charge.refunded", livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id=charge, payment_intent=pi, refunds=SimpleNamespace(data=data))))


def _dispute_event(event_id, pi, dispute_id="dp_1", amount=600, status="needs_response",
                   kind="charge.dispute.created", charge="ch_adj_1"):
    return SimpleNamespace(id=event_id, type=kind, livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id=dispute_id, payment_intent=pi, charge=charge, amount=amount,
            currency="usd", status=status, created=1700000500)))


def _adjustments(c, rental_id):
    r = c.get(f"/api/v1/admin/rentals/{rental_id}/adjustments", headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["adjustments"]


def test_refund_is_recorded_once_as_a_signed_fact_with_unsettled_fees(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)

    assert _send(c, monkeypatch, _refund_event("evt_refund_1", pi)).status_code == 200
    adjustments = _adjustments(c, rental_id)
    assert len(adjustments) == 1
    row = adjustments[0]
    assert row["source_type"] == "refund"
    assert row["source_object_id"] == "re_1"
    assert row["gross_amount_minor"] == -600  # funds leaving JUICED
    assert row["financial_state"] == "refunded"
    assert row["fee_amount_minor"] is None and row["net_amount_minor"] is None
    assert row["fees_settled"] is False

    # A refund records an adjustment; it must not rewrite the rental's payment history.
    db = sessions()
    assert db.get(Rental, rental_id).payment_status == "succeeded"
    db.close()


def test_duplicate_refund_event_is_ignored(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    first = _send(c, monkeypatch, _refund_event("evt_refund_1", pi))
    assert first.status_code == 200 and first.json().get("duplicate") is not True
    repeat = _send(c, monkeypatch, _refund_event("evt_refund_1", pi))
    assert repeat.json()["duplicate"] is True
    assert len(_adjustments(c, rental_id)) == 1


def test_second_partial_refund_adds_one_more_adjustment(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    _send(c, monkeypatch, _refund_event("evt_refund_1", pi, refunds=(("re_1", 400),)))
    # A later event re-lists re_1 (already recorded) plus the new re_2.
    _send(c, monkeypatch, _refund_event("evt_refund_2", pi, refunds=(("re_2", 200), ("re_1", 400))))
    rows = {a["source_object_id"]: a for a in _adjustments(c, rental_id)}
    assert set(rows) == {"re_1", "re_2"}
    assert rows["re_1"]["gross_amount_minor"] == -400
    assert rows["re_2"]["gross_amount_minor"] == -200


def test_dispute_created_then_closed_updates_state_without_duplicating(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    _send(c, monkeypatch, _dispute_event("evt_dispute_open", pi))
    opened = _adjustments(c, rental_id)
    assert len(opened) == 1
    assert opened[0]["source_type"] == "dispute"
    assert opened[0]["gross_amount_minor"] == -600
    assert opened[0]["financial_state"] == "disputed"

    _send(c, monkeypatch, _dispute_event("evt_dispute_closed", pi, status="lost",
                                         kind="charge.dispute.closed"))
    closed = _adjustments(c, rental_id)
    assert len(closed) == 1  # same dispute object, not a new row
    assert closed[0]["financial_state"] == "dispute_lost"


def test_dispute_won_close_records_recovery_state(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    _send(c, monkeypatch, _dispute_event("evt_d_open", pi))
    _send(c, monkeypatch, _dispute_event("evt_d_won", pi, status="won",
                                         kind="charge.dispute.closed"))
    assert _adjustments(c, rental_id)[0]["financial_state"] == "dispute_won"


def test_refund_for_unknown_payment_intent_is_acked_without_recording(client, monkeypatch):
    c, sessions = client
    rental_id, _ = _paid_rental(c, sessions)
    response = _send(c, monkeypatch, _refund_event("evt_orphan", "pi_not_ours",
                                                   refunds=(("re_orphan", 600),)))
    assert response.status_code == 200  # Stripe must not be told to retry forever
    assert _adjustments(c, rental_id) == []
    db = sessions()
    assert db.query(StripeFinancialAdjustment).count() == 0
    receipt = db.get(StripeAdjustmentEvent, "evt_orphan")
    assert receipt is not None and receipt.error_code == "unmatched"
    db.close()


def test_settlements_report_reflects_recorded_adjustments(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    _send(c, monkeypatch, _refund_event("evt_refund_1", pi))
    summary = c.get("/api/v1/admin/settlements", headers=ADMIN).json()["adjustments"]
    assert summary["count"] == 1
    assert summary["recorded_gross_minor"] == -600
    assert summary["fees_unsettled_count"] == 1


def test_rental_adjustments_endpoint_requires_admin(client, monkeypatch):
    c, sessions = client
    rental_id, pi = _paid_rental(c, sessions)
    station = station_device_headers(c, ADMIN, "machine-adj")
    assert c.get(f"/api/v1/admin/rentals/{rental_id}/adjustments", headers=station).status_code == 401
    assert c.get(f"/api/v1/admin/rentals/{rental_id}/adjustments").status_code == 401
