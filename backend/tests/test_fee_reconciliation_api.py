import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Rental
import app.main as main_module


ADMIN_TOKEN = "test-admin-token-0123456789-abcdefghijklmnop"
ADMIN = {"Authorization": "Bearer " + ADMIN_TOKEN}


@pytest.fixture()
def fee_client(monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", ADMIN_TOKEN)
    monkeypatch.setenv("JUICED_RATE_LIMIT_HMAC_SECRET", "test-rate-limit-hmac-secret-at-least-32-chars")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app, client=("127.0.0.1", 12345)) as client:
        yield client, sessions
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def make_paid_rental(client, sessions, rental_id, machine_id, location_name="Test Venue", amount_minor=600):
    machine = client.post("/api/v1/admin/machines", headers=ADMIN, json={
        "id": machine_id, "name": machine_id, "location_name": location_name,
        "station_did": "DID-" + machine_id.upper()
    })
    assert machine.status_code == 200, machine.text
    rental = client.post("/api/v1/admin/rentals", headers=ADMIN, json={
        "id": rental_id, "machine_id": machine_id, "amount_minor": amount_minor,
        "duration_minutes": 30
    })
    assert rental.status_code == 200, rental.text
    db = sessions()
    row = db.get(Rental, rental_id)
    row.payment_intent_id = "pi_" + rental_id
    row.payment_status = "succeeded"
    db.commit()
    db.close()


def test_actual_fee_reconciliation_is_idempotent_and_updates_owner_summary(fee_client, monkeypatch):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-fee-actual", "machine-fee-actual", amount_minor=600)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []

    def actual_fee(payment_intent_id):
        calls.append(payment_intent_id)
        return {"charge_id":"ch_fee_actual","balance_transaction_id":"txn_fee_actual",
                "gross_minor":600,"fee_minor":75,"currency":"usd"}

    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", actual_fee)
    response = client.post("/api/v1/admin/rentals/rental-fee-actual/reconcile-fees", headers=ADMIN)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "reconciled"
    assert data["gross_minor"] == 600
    assert data["stripe_fee_minor"] == 75
    assert data["net_after_stripe_minor"] == 525
    assert data["location_commission_minor"] == 79
    assert data["juiced_net_minor"] == 446
    assert data["charge_id"] == "ch_fee_actual"
    assert data["balance_transaction_id"] == "txn_fee_actual"

    duplicate = client.post("/api/v1/admin/rentals/rental-fee-actual/reconcile-fees", headers=ADMIN)
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True
    assert calls == ["pi_rental-fee-actual"]

    summary = client.get("/api/v1/admin/summary", headers=ADMIN).json()
    assert summary["stripe_fee_minor"] == 75
    assert summary["net_after_stripe_minor"] == 525
    assert summary["location_commission_minor"] == 79
    assert summary["juiced_net_minor"] == 446
    assert summary["fee_reconciliation_pending_count"] == 0


def test_missing_balance_transaction_stays_pending_and_is_not_counted_as_net(fee_client, monkeypatch):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-fee-pending", "machine-fee-pending", amount_minor=900)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", lambda payment_intent_id: None)
    response = client.post("/api/v1/admin/rentals/rental-fee-pending/reconcile-fees", headers=ADMIN)
    assert response.status_code == 200
    assert response.json()["status"] == "pending"

    db = sessions()
    saved = db.get(Rental, "rental-fee-pending")
    assert saved.fee_reconciliation_status == "pending"
    assert saved.stripe_fee_minor is None
    assert saved.location_commission_minor is None
    db.close()

    summary = client.get("/api/v1/admin/summary", headers=ADMIN).json()
    assert summary["fee_reconciliation_pending_count"] == 1
    assert summary["fee_reconciliation_pending_gross_minor"] == 900
    assert summary["net_after_stripe_minor"] == 0


def test_invalid_fee_or_currency_does_not_create_commission(fee_client, monkeypatch):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-fee-invalid", "machine-fee-invalid", amount_minor=600)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", lambda payment_intent_id: {
        "charge_id":"ch_fee_invalid","balance_transaction_id":"txn_fee_invalid",
        "gross_minor":600,"fee_minor":601,"currency":"usd"
    })
    response = client.post("/api/v1/admin/rentals/rental-fee-invalid/reconcile-fees", headers=ADMIN)
    assert response.status_code == 502
    db = sessions()
    saved = db.get(Rental, "rental-fee-invalid")
    assert saved.fee_reconciliation_status == "pending"
    assert saved.stripe_fee_minor is None
    db.close()

    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", lambda payment_intent_id: {
        "charge_id":"ch_fee_wrong_currency","balance_transaction_id":"txn_fee_wrong_currency",
        "gross_minor":600,"fee_minor":50,"currency":"eur"
    })
    currency = client.post("/api/v1/admin/rentals/rental-fee-invalid/reconcile-fees", headers=ADMIN)
    assert currency.status_code == 502


def test_gross_amount_mismatch_never_persists_a_commission(fee_client, monkeypatch):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-fee-gross-mismatch", "machine-fee-gross-mismatch", amount_minor=600)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", lambda payment_intent_id: {
        "charge_id": "ch_fee_gross_mismatch", "balance_transaction_id": "txn_fee_gross_mismatch",
        "gross_minor": 601, "fee_minor": 50, "currency": "usd"
    })
    response = client.post("/api/v1/admin/rentals/rental-fee-gross-mismatch/reconcile-fees", headers=ADMIN)
    assert response.status_code == 502
    db = sessions()
    saved = db.get(Rental, "rental-fee-gross-mismatch")
    assert saved.fee_reconciliation_status == "pending"
    assert saved.stripe_fee_minor is None
    assert saved.location_commission_minor is None
    assert saved.stripe_charge_id is None
    db.close()


def test_location_settlement_report_includes_provenance_and_reconciled_totals(fee_client, monkeypatch):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-settlement-report", "machine-settlement-report",
                     location_name="PCB Break Room", amount_minor=900)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(main_module, "retrieve_stripe_fee_details", lambda payment_intent_id: {
        "charge_id":"ch_settlement_report","balance_transaction_id":"txn_settlement_report",
        "gross_minor":900,"fee_minor":100,"currency":"usd"
    })
    reconciled = client.post("/api/v1/admin/rentals/rental-settlement-report/reconcile-fees", headers=ADMIN)
    assert reconciled.status_code == 200, reconciled.text

    report = client.get("/api/v1/admin/settlements?location_name=PCB%20Break%20Room", headers=ADMIN)
    assert report.status_code == 200, report.text
    data = report.json()
    assert len(data["locations"]) == 1
    location = data["locations"][0]
    assert location["location_name"] == "PCB Break Room"
    assert location["gross_minor"] == 900
    assert location["stripe_fee_minor"] == 100
    assert location["net_after_stripe_minor"] == 800
    assert location["location_commission_minor"] == 120
    assert location["juiced_net_minor"] == 680
    assert data["rentals"][0]["stripe_balance_transaction_id"] == "txn_settlement_report"
    assert data["pending_fee_rental_count"] == 0


def test_settlement_report_requires_complete_timezone_aware_range(fee_client):
    client, _ = fee_client
    assert client.get("/api/v1/admin/settlements?start=2026-12-01T00:00:00Z", headers=ADMIN).status_code == 400
    assert client.get("/api/v1/admin/settlements?start=2026-12-02T00:00:00Z&end=2026-12-01T00:00:00Z", headers=ADMIN).status_code == 400
    assert client.get("/api/v1/admin/settlements?start=2026-12-01T00:00:00&end=2026-12-02T00:00:00", headers=ADMIN).status_code == 400


SETTLEMENT_FIELDS = {
    "stripe_charge_id", "stripe_balance_transaction_id", "stripe_fee_currency",
    "stripe_fee_minor", "net_after_stripe_minor", "location_commission_minor",
    "juiced_net_minor", "fee_reconciliation_status", "fee_reconciled_at",
}


def test_settlement_fields_are_admin_only(fee_client):
    client, sessions = fee_client
    make_paid_rental(client, sessions, "rental-fee-private", "machine-fee-private")
    issued = client.post("/api/v1/admin/machines/machine-fee-private/device-credentials",
                         headers=ADMIN, json={"label": "CI station"})
    assert issued.status_code == 200, issued.text
    station = {"Authorization": "Bearer " + issued.json()["token"]}
    db = sessions()
    db.get(Rental, "rental-fee-private").station_did = "DID-MACHINE-FEE-PRIVATE"
    db.commit()
    db.close()

    status = client.get("/api/v1/rentals/rental-fee-private", headers=station)
    assert status.status_code == 200, status.text
    assert status.json()["amount_minor"] == 600
    assert not SETTLEMENT_FIELDS & status.json().keys()

    created = client.post("/api/v1/device/rentals",
                          headers={**station, "Idempotency-Key": "settlement-privacy-key"},
                          json={"id": "rental-fee-private-new", "plan_id": "30_minutes"})
    assert created.status_code == 200, created.text
    assert not SETTLEMENT_FIELDS & created.json().keys()

    rows = client.get("/api/v1/admin/rentals", headers=ADMIN).json()
    assert rows and all(SETTLEMENT_FIELDS <= row.keys() for row in rows)
